#!/usr/bin/env python3
"""Host regression: actual SDK read methods, mocked guest memory and storage."""
import argparse,pathlib,subprocess,tempfile
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--sdk",required=True,type=pathlib.Path)
    sdk=p.parse_args().sdk
    s=(sdk/"src/system/xfile.cpp").read_text()
    shim=(sdk/"src/kernel/xboxkrnl/xboxkrnl_io.cpp").read_text()
    for name, next_name in [("NtReadFile_entry", "NtReadFileScatter_entry"), ("NtReadFileScatter_entry", "NtWriteFile_entry")]:
        section=shim[shim.index("u32 "+name+"("):shim.index("u32 "+next_name+"(")]
        assert section.count("file->CompleteRead(")==1
        assert "apc_context.guest_address(), false)" in section
        assert section.rindex("io_status_block->information =") < section.index("file->CompleteRead(") < section.index("ev->Set(0, false)")
    methods=s[s.index("X_STATUS XFile::ReadInternal("):s.index("X_STATUS XFile::Write(")]
    code=r'''
#include <cassert>
#include <cstdint>
#include <cstddef>
#include <cstring>
#include <mutex>
#include <span>
#include <algorithm>
#include <vector>
#include <iostream>
using X_STATUS=int;
constexpr int X_STATUS_SUCCESS=0,X_STATUS_ACCESS_VIOLATION=-1;
bool XSUCCEEDED(int s){return s>=0;}
namespace rex{
template<class T> struct be {T raw; operator T()const{return __builtin_bswap32(raw);}};
namespace thread {struct global_critical_region{static int AcquireDirect(){return 0;}};}
namespace memory {
enum class HeapType{kGuestPhysical,kVirtual};
enum class PageAccess{kReadWrite};
struct BaseHeap{HeapType heap_type()const{return HeapType::kVirtual;}};
struct PhysicalHeap:BaseHeap{
PageAccess QueryRangeAccess(uint32_t,uint32_t){return PageAccess::kReadWrite;}
uint32_t GetPhysicalAddress(uint32_t a){return a;}
void TriggerCallbacks(int,uint32_t,uint32_t,bool,bool){}
};
}
}
namespace memory=rex::memory;
struct Mem{
std::vector<uint8_t> data=std::vector<uint8_t>(16384);
memory::BaseHeap heap;
memory::BaseHeap* LookupHeap(uint32_t){return &heap;}
uint8_t* TranslateVirtual(uint32_t a){return data.data()+a;}
uint8_t* TranslatePhysical(uint32_t a){return TranslateVirtual(a);}
};
struct File{
size_t size=10000;std::vector<uint64_t> offsets;bool fail=false;
X_STATUS ReadSync(std::span<uint8_t> b,size_t offset,size_t* n){
offsets.push_back(offset);
if(fail)return -2;
*n=offset>=size?0:std::min(b.size(),size-offset);
std::fill_n(b.data(),*n,uint8_t(0x42));
return 0;
}
};
struct XIOCompletion{struct IONotification{uint32_t apc_context,num_bytes;X_STATUS status;};};
struct Event{int n=0;void Set(){++n;}};
struct XFile{
std::mutex file_lock_; uint64_t position_=0;Mem m;File f;File* file_=&f;Event e;Event* async_event_=&e;
Mem* memory(){return &m;}
int notifications=0; XIOCompletion::IONotification last{};
void NotifyIOCompletionPorts(XIOCompletion::IONotification& n){++notifications;last=n;}
X_STATUS ReadInternal(uint32_t,uint32_t,uint64_t,uint32_t*,uint32_t,bool);
X_STATUS ReadScatter(uint32_t,uint32_t,uint64_t,uint32_t*,uint32_t,bool=true);
void CompleteRead(X_STATUS,uint32_t,uint32_t);
void segments(){uint32_t a=__builtin_bswap32(4096u),b=__builtin_bswap32(8192u);memcpy(m.data.data(),&a,4);memcpy(m.data.data()+4,&b,4);}
};
''' + methods + r'''
int main(){
unsigned tests=0;uint32_t n;
{XFile x;x.position_=300;assert(x.ReadInternal(4096,20,0,&n,0,true)==0);assert(n==20&&x.position_==20&&x.f.offsets[0]==0&&x.e.n==1);++tests;}
for(uint64_t offset:{uint64_t(-1),uint64_t(-2)}){
 XFile x;x.position_=300;assert(x.ReadInternal(4096,20,offset,&n,0,false)==0);assert(n==20&&x.position_==320&&x.f.offsets[0]==300);++tests;
}
{XFile x;x.position_=300;assert(x.ReadInternal(4096,20,100,&n,0,false)==0);assert(x.position_==120);++tests;}
{XFile x;x.position_=300;x.f.fail=true;assert(x.ReadInternal(4096,20,0,&n,0,false)==-2);assert(x.position_==300&&n==0);++tests;}
for(uint64_t offset:{uint64_t(0),uint64_t(-1),uint64_t(-2),uint64_t(100)}){
 XFile x;x.position_=300;x.segments();uint64_t base=offset>=uint64_t(-2)?300:offset;
 assert(x.ReadScatter(0,5000,offset,&n,0)==0);
 assert(n==5000&&x.position_==base+5000&&x.f.offsets.size()==2&&x.f.offsets[0]==base&&x.f.offsets[1]==base+4096&&x.e.n==1);++tests;
}
{XFile x;x.position_=100;x.f.size=1100;x.segments();assert(x.ReadScatter(0,5000,uint64_t(-1),&n,0)==0);assert(n==1000&&x.position_==1100&&x.f.offsets.size()==1);++tests;}
{XFile x;x.position_=100;x.f.size=100;x.segments();assert(x.ReadScatter(0,5000,uint64_t(-1),&n,0)==0);assert(n==0&&x.position_==100&&x.f.offsets.size()==1);++tests;}
{XFile x;assert(x.ReadInternal(4096,20,0,&n,123,false)==0);assert(x.e.n==0&&x.notifications==0);x.CompleteRead(0,n,123);assert(x.e.n==1&&x.notifications==1&&x.last.num_bytes==20&&x.last.apc_context==123);++tests;}
{XFile x;x.segments();assert(x.ReadScatter(0,5000,0,&n,321,false)==0);assert(x.e.n==0&&x.notifications==0);x.CompleteRead(0,n,321);assert(x.e.n==1&&x.notifications==1&&x.last.num_bytes==5000&&x.last.apc_context==321);++tests;}
{XFile x;x.f.fail=true;assert(x.ReadInternal(4096,20,0,&n,7,false)==-2);assert(x.e.n==0&&x.notifications==0);x.CompleteRead(-2,n,7);assert(x.e.n==1&&x.notifications==1&&x.last.status==-2&&x.last.num_bytes==0);++tests;}
std::cout<<tests<<" file offset/scatter/completion cases passed\n";
}
'''
    with tempfile.TemporaryDirectory() as tmp:
        d=pathlib.Path(tmp)
        (d/"test.cpp").write_text(code)
        subprocess.run(["g++","-std=c++23","-fsanitize=undefined","-fno-sanitize-recover=all",str(d/"test.cpp"),"-o",str(d/"test")],check=True)
        subprocess.run([str(d/"test")],check=True,timeout=10)
if __name__=="__main__":main()
