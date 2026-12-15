#!/usr/bin/env python3
"""Regression for the SDK's real GetTLSValue/SetTLSValue methods."""
import argparse
import pathlib
import subprocess
import tempfile

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sdk", required=True, type=pathlib.Path)
    source=(p.parse_args().sdk/"src/system/xthread.cpp").read_text()
    start=source.index("namespace {\n// TLS slots begin")
    end=source.index("uint32_t XThread::suspend_count()",start)
    code=r"""
#include <cassert>
#include <cstdint>
#include <iostream>
struct Mem {
    unsigned calls=0;
    uint32_t last=0, cell=0;
    uint32_t* TranslateVirtual(uint32_t address) {
        ++calls; last=address; return &cell;
    }
};
namespace memory {
template<class T> T load_and_swap(uint32_t* p){return __builtin_bswap32(*p);}
template<class T> void store_and_swap(uint32_t* p,T v){*p=__builtin_bswap32(v);}
}
struct XThread {
    uint32_t tls_static_address_,tls_dynamic_address_,tls_total_size_;
    Mem m;
    Mem* memory(){return &m;}
    bool GetTLSValue(uint32_t,uint32_t*);
    bool SetTLSValue(uint32_t,uint32_t);
};
""" + source[start:end] + r"""
int main(){
    unsigned tests=0;
    auto check=[&](uint32_t base,uint32_t dynamic,uint32_t total,uint32_t slot,
                   bool valid,uint32_t address=0){
        XThread t{base,dynamic,total,{}};
        uint32_t out=0xAABBCCDD;
        assert(t.SetTLSValue(slot,0x12345678)==valid);
        assert(t.GetTLSValue(slot,&out)==valid);
        if(valid){
            assert(t.m.calls==2 && t.m.last==address);
            assert(out==0x12345678 && t.m.cell==0x78563412);
        }else{
            assert(t.m.calls==0 && t.m.cell==0 && out==0xAABBCCDD);
        }
        ++tests;
    };
    check(0x1000,0x1000,16,0,true,0x1000);
    check(0x1000,0x1000,16,3,true,0x100c);
    check(0x1000,0x1000,16,4,false);
    check(0x1000,0x1010,32,0,true,0x1010);
    check(0x1000,0x1010,32,3,true,0x101c);
    check(0x1000,0x1010,32,4,false);
    check(0x1000,0x1010,32,7,false);
    check(0x1000,0x1010,32,0x40000000,false);
    check(0x1000,0x1010,32,0xffffffff,false);
    check(0x1000,0x1000,0,0,false);
    check(0x1000,0x1000,3,0,false);
    check(0x1000,0x1010,16,0,false);
    check(0x1000,0x1011,16,0,false);
    check(0x1000,0xfff,16,0,false);
    check(0xfffffff0,0xfffffff0,16,3,true,0xfffffffc);
    check(0xfffffff0,0xfffffff0,32,4,false);
    check(0xfffffff0,0xffffffff,32,0,false);
    check(0x1000,0x1001,5,0,true,0x1001);
    check(0x1000,0x1001,4,0,false);
    std::cout<<tests<<" TLS slot read/write pairs passed\n";
}
"""
    with tempfile.TemporaryDirectory() as tmp:
        d=pathlib.Path(tmp)
        (d/"test.cpp").write_text(code)
        subprocess.run(["g++","-std=c++23","-fsanitize=undefined","-fno-sanitize-recover=all",str(d/"test.cpp"),"-o",str(d/"test")],check=True)
        subprocess.run([str(d/"test")],check=True,timeout=10)
if __name__=="__main__":
    main()
