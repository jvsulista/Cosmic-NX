#!/usr/bin/env python3
"""Test the actual priority mapping and PM4 wait paths with host mocks."""
import argparse,pathlib,subprocess,tempfile

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sdk",type=pathlib.Path,required=True)
    sdk=p.parse_args().sdk
    x=(sdk/"src/system/xthread.cpp").read_text()
    cp=(sdk/"src/graphics/command_processor.cpp").read_text()
    h=(sdk/"src/core/threading_switch.h").read_text()
    start=x.index("int SwitchPriorityFor(")
    policy=x[start:x.index("\n}  // namespace",start)]
    constants="\n".join(l for l in h.splitlines() if l.startswith("#define REX_SWITCH_PRIO_") and not l.startswith("#define REX_SWITCH_PRIO_GUEST"))
    import re
    constants+="\n"+re.search(r"#define REX_SWITCH_PRIO_GUEST\s+0x[0-9A-Fa-f]+",h).group()
    f=cp.index("bool CommandProcessor::ExecutePacketType3_WAIT_REG_MEM(")
    start=cp.index("      // Wait.",f)
    end=cp.index("\n    }\n  } while (!matched);",start)
    waits=cp[start:end]
    code=r"""
#include <algorithm>
#include <cassert>
#include <chrono>
#include <cstdint>
#include <iostream>
#include <string_view>
#define __SWITCH__ 1
""" + constants + "\n" + policy + r"""
bool vsync=true,worker_running_=true;
int prepare=0,finish=0,syncs=0,yields=0,sleeps=0;
long long last_us=0;
#define REXCVAR_GET(name) (name)
namespace rex::thread {
void Sleep(std::chrono::microseconds d){++sleeps;last_us=d.count();}
void MaybeYield(){++yields;}
void SyncMemory(){++syncs;}
}
void PrepareForWait(){++prepare;}
void ReturnFromWait(){++finish;}
bool probe(uint32_t wait){
""" + waits + r"""
return true;
}
void reset(){prepare=finish=syncs=yields=sleeps=0;last_us=0;worker_running_=true;}
int main(){
 int tests=0;
 for(auto name:{"GPU Commands (F8000020)","GPU VSync","Kernel Dispatch","unknown",""}){
   assert(SwitchPriorityFor(false,name)==REX_SWITCH_PRIO_GUEST);++tests;
 }
 for(auto name:{"Audio Worker (F8000014)","XMA Decoder"}){
   assert(SwitchPriorityFor(false,name)==REX_SWITCH_PRIO_AUDIO);++tests;
   assert(SwitchPriorityFor(true,name)==REX_SWITCH_PRIO_GUEST);++tests;
 }
 for(bool v:{false,true}){
   vsync=v;
   for(uint32_t wait:{0u,255u,256u,512u,0xffffffffu}){
     reset();assert(probe(wait));
     assert(sleeps==1&&yields==0&&syncs==1);
     assert(prepare==(wait>=256)&&finish==prepare);
     assert(last_us==(v&&wait>=256?1000LL*std::min(wait/256,50u):100LL));
     ++tests;
   }
 }
 reset();worker_running_=false;assert(!probe(256));assert(prepare==1&&finish==1);++tests;
 std::cout<<tests<<" scheduling-policy and PM4 wait cases passed\n";
}
"""
    with tempfile.TemporaryDirectory() as tmp:
        d=pathlib.Path(tmp)
        (d/"test.cpp").write_text(code)
        subprocess.run(["g++","-std=c++23","-fsanitize=undefined","-fno-sanitize-recover=all",str(d/"test.cpp"),"-o",str(d/"test")],check=True)
        subprocess.run([str(d/"test")],check=True,timeout=10)
if __name__=="__main__":main()
