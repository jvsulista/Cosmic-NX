#!/usr/bin/env python3
"""Isolated tests of the SDK command-list error handling (no GPU)."""
import argparse, pathlib, subprocess, tempfile

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sdk",type=pathlib.Path,required=True)
    sdk=p.parse_args().sdk.resolve()
    source=(sdk/"src/graphics/command_processor.cpp").read_text()
    start=source.index("uint32_t CommandProcessor::ExecutePrimaryBuffer(")
    end=source.index("bool CommandProcessor::ExecutePacket(memory::RingBuffer* reader)",start)
    with tempfile.TemporaryDirectory() as tmp:
        d=pathlib.Path(tmp)
        inc=d/"inc/rex"
        (inc/"memory").mkdir(parents=True)
        (inc/"memory/ring_buffer.h").write_bytes((sdk/"include/rex/memory/ring_buffer.h").read_bytes())
        (inc/"assert.h").write_text("#pragma once\n#include <cassert>\n#define assert_true(x) assert(x)\n")
        (inc/"types.h").write_text("#pragma once\n#include <cstdint>\n#include <cstddef>\nnamespace rex { template<class T> T byte_swap(T v){static_assert(sizeof(T)==4);return __builtin_bswap32(v);} }\n")
        harness=r"""
#include <rex/memory/ring_buffer.h>
#include <array>
#include <cassert>
#include <iostream>
#include <string>
#define SCOPE_profile_cpu_f(...) ((void)0)
#define __SWITCH__ 1
namespace memory=rex::memory;
namespace rex::memory {
template<class T> void store_and_swap(uint8_t* ptr,T value) {
  const T raw=rex::byte_swap(value);
  __builtin_memcpy(ptr,&raw,sizeof(T));
}
}
struct Failure {std::string kind;uint32_t addr,offset,end;};
[[noreturn]] void CosmicCommandBufferFailure(const char* k,uint32_t a,uint32_t o,uint32_t e) {
  throw Failure{k,a,o,e};
}
struct Mem {
  std::array<uint32_t,16> buf{};
  uint8_t* TranslatePhysical(uint32_t p){return reinterpret_cast<uint8_t*>(buf.data())+p;}
};
struct CommandProcessor {
  Mem mem;
  Mem* memory_=&mem;
  uint32_t primary_buffer_ptr_=0,primary_buffer_size_=32,read_ptr_update_freq_=0,read_ptr_writeback_ptr_=48;
  unsigned calls=0,ends=0,fail_on=0;
  uint32_t ExecutePrimaryBuffer(uint32_t,uint32_t);
  void ExecuteIndirectBuffer(uint32_t,uint32_t);
  void ExecutePacket(uint32_t,uint32_t);
  bool ExecutePacket(memory::RingBuffer* r) {
    ++calls; r->ReadAndSwap<uint32_t>();
    return calls!=fail_on;
  }
  void OnPrimaryBufferEnd(){++ends;}
};
""" + source[start:end] + r"""
int main(){
  unsigned tests=0;
  {CommandProcessor c; assert(c.ExecutePrimaryBuffer(0,3)==3);
   assert(c.calls==3 && c.ends==1); ++tests;}
  {CommandProcessor c; assert(c.ExecutePrimaryBuffer(7,2)==2);
   assert(c.calls==3 && c.ends==1); ++tests;}
  for(unsigned fail : {1u,2u,3u}) {
    CommandProcessor c;c.fail_on=fail;
    bool caught=false;
    try {c.ExecutePrimaryBuffer(0,3);} catch(const Failure& f) {
      caught=true;assert(f.kind=="primary" && f.offset==4*(fail-1) && f.end==12);
    }
    assert(caught && c.calls==fail && c.ends==0 && c.mem.buf[12]==0);++tests;
  }
  {CommandProcessor c;c.fail_on=2;bool caught=false;
   try {c.ExecutePrimaryBuffer(7,2);}catch(const Failure& f){
     caught=true;assert(f.kind=="primary" && f.offset==0 && f.end==8);}
   assert(caught && c.ends==0 && c.calls==2);++tests;}
  for(bool indirect : {false,true}){
    CommandProcessor c;c.fail_on=2;bool caught=false;
    try {if(indirect)c.ExecuteIndirectBuffer(0,3);else c.ExecutePacket(0,3);}
    catch(const Failure& f){caught=true;assert(f.kind==(indirect?"indirect":"direct") && f.offset==4 && f.end==12);}
    assert(caught && c.calls==2);++tests;
    CommandProcessor ok;if(indirect)ok.ExecuteIndirectBuffer(0,3);else ok.ExecutePacket(0,3);
    assert(ok.calls==3);++tests;
  }
  std::cout<<tests<<" command-list failure cases passed\n";
}
"""
        (d/"test.cpp").write_text(harness)
        subprocess.run(["g++","-std=c++23","-fsanitize=undefined","-fno-sanitize-recover=all","-I"+str(d/"inc"),str(sdk/"src/core/ring_buffer.cpp"),str(d/"test.cpp"),"-o",str(d/"test")],check=True)
        subprocess.run([str(d/"test")],check=True)
if __name__=="__main__":main()
