#!/usr/bin/env python3
import argparse, pathlib, re, subprocess, tempfile

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--sdk",required=True,type=pathlib.Path)
    sdk=p.parse_args().sdk.resolve()
    source=(sdk/"src/graphics/command_processor.cpp").read_text()
    header=(sdk/"include/rex/graphics/xenos.h").read_text()
    def section(start,end):
        i=source.index(start)
        return source[i:source.index(end,i)]
    enum=header[header.index("enum Type3Opcode {"):]
    enum=enum[:enum.index("};")+2]
    helper=section("constexpr uint32_t CosmicMinType3Payload(", "ReadbackResolveMode ParseReadbackResolveMode")
    type1=section("bool CommandProcessor::ExecutePacketType1(", "bool CommandProcessor::ExecutePacketType2(")
    type3=section("bool CommandProcessor::ExecutePacketType3(", "bool CommandProcessor::ExecutePacketType3_ME_INIT(")
    handlers=sorted(set(re.findall(r"result = (ExecutePacketType3_\w+)\(",type3)))
    with tempfile.TemporaryDirectory() as tmp:
        d=pathlib.Path(tmp)
        inc=d/"inc/rex"
        (inc/"memory").mkdir(parents=True)
        (inc/"memory/ring_buffer.h").write_bytes((sdk/"include/rex/memory/ring_buffer.h").read_bytes())
        (inc/"assert.h").write_text("#pragma once\n#include <cassert>\n#define assert_true(x) assert(x)\n#define assert_always() ((void)0)\n")
        (inc/"types.h").write_text("#pragma once\n#include <cstdint>\n#include <cstddef>\nnamespace rex { template<class T> T byte_swap(T v) { static_assert(sizeof(T)==4); return __builtin_bswap32(v); } }\n")
        code=r'''
#include <rex/memory/ring_buffer.h>
#include <array>
#include <cassert>
#include <iostream>
#include <vector>
#include <utility>
#define REXGPU_ERROR(...) ((void)0)
#define REXGPU_INFO(...) ((void)0)
using rex::memory::RingBuffer;
namespace memory=rex::memory;
''' + enum + helper + r'''
struct CommandProcessor {
  unsigned calls=0;
  bool underconsume=false;
  uint64_t bin_select_=1,bin_mask_=1;
  std::vector<std::pair<uint32_t,uint32_t>> writes;
  void WriteRegister(uint32_t i,uint32_t v){writes.emplace_back(i,v);}
  bool ExecutePacketType1(RingBuffer*,uint32_t);
  bool ExecutePacketType3(RingBuffer*,uint32_t);
''' + "\n".join("  bool "+h+"(RingBuffer* r,uint32_t,uint32_t n){++calls;r->AdvanceRead((n-(underconsume?1:0))*4);return true;}" for h in handlers) + "};\n" + type1 + type3 + r'''
static unsigned tests=0;
static void check(uint32_t opcode,unsigned declared,unsigned available,unsigned offset,
                  bool expected,bool predicated=false,bool underconsume=false){
  std::array<uint32_t,32> buf{};
  RingBuffer r(reinterpret_cast<uint8_t*>(buf.data()),sizeof(buf));
  r.set_read_offset(offset*4);r.set_write_offset((offset+available)*4);
  CommandProcessor c;c.underconsume=underconsume;if(predicated)c.bin_mask_=0;
  const uint32_t packet=0xc0000000u|((declared-1)<<16)|(opcode<<8)|unsigned(predicated);
  bool result=c.ExecutePacketType3(&r,packet);
  assert(result==expected);
  if(expected) assert(r.read_offset()==((offset+declared)*4)%sizeof(buf));
  else if(!underconsume){assert(c.calls==0);assert(r.read_offset()==offset*4);}
  if(predicated)assert(c.calls==0);
  ++tests;
}
int main(){
  const std::pair<uint32_t,unsigned> fixed[]={
    {PM4_DRAW_INDX,2},{PM4_INDIRECT_BUFFER,2},{PM4_INDIRECT_BUFFER_PFD,2},
    {PM4_REG_TO_MEM,2},{PM4_IM_LOAD,2},{PM4_IM_LOAD_IMMEDIATE,2},
    {PM4_EVENT_WRITE_EXT,2},{PM4_SET_BIN_MASK,2},{PM4_SET_BIN_SELECT,2},
    {PM4_REG_RMW,3},{PM4_LOAD_ALU_CONSTANT,3},{PM4_EVENT_WRITE_SHD,3},
    {PM4_XE_SWAP,4},{PM4_WAIT_REG_MEM,5},{PM4_COND_WRITE,6}};
  for(auto [op,n]:fixed){
    check(op,n-1,n+1,4,false);
    check(op,n,n,31,true);
    check(op,n,n-1,4,false);
  }
  check(PM4_WAIT_REG_MEM,1,1,31,true,true);
  check(PM4_IM_LOAD,2,2,4,false,false,true);
  check(PM4_NOP,1,1,31,true);
  for(unsigned n: {0u,1u,2u}){
    std::array<uint32_t,8> buf{};
    buf[7]=__builtin_bswap32(123u);buf[0]=__builtin_bswap32(456u);
    RingBuffer r(reinterpret_cast<uint8_t*>(buf.data()),sizeof(buf));
    r.set_read_offset(28);r.set_write_offset((7+n)*4);
    CommandProcessor c;bool ok=c.ExecutePacketType1(&r,(2<<11)|1);
    assert(ok==(n==2));assert(c.writes.size()==(n==2?2:0));
    if(ok){assert(c.writes[0].second==123u);assert(c.writes[1].second==456u);}
    else assert(r.read_offset()==28);
    ++tests;
  }
  std::cout<<tests<<" PM4 dispatcher cases passed\n";
}
'''
        (d/"test.cpp").write_text(code)
        subprocess.run(["g++","-std=c++23","-fsanitize=undefined","-fno-sanitize-recover=all","-I"+str(d/"inc"),str(sdk/"src/core/ring_buffer.cpp"),str(d/"test.cpp"),"-o",str(d/"test")],check=True)
        subprocess.run([str(d/"test")],check=True)
if __name__=="__main__": main()
