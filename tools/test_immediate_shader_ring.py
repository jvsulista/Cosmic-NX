#!/usr/bin/env python3
"""Host isolation test using the actual SDK ring and immediate shader handler."""
import argparse, pathlib, subprocess, tempfile

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sdk", required=True, type=pathlib.Path)
    sdk=p.parse_args().sdk.resolve()
    source=(sdk/"src/graphics/command_processor.cpp").read_text()
    start=source.index("bool CommandProcessor::ExecutePacketType3_IM_LOAD_IMMEDIATE(")
    end=source.index("bool CommandProcessor::ExecutePacketType3_INVALIDATE_STATE(",start)
    with tempfile.TemporaryDirectory() as tmp:
        d=pathlib.Path(tmp)
        inc=d/"inc/rex"
        (inc/"memory").mkdir(parents=True)
        (inc/"memory/ring_buffer.h").write_bytes((sdk/"include/rex/memory/ring_buffer.h").read_bytes())
        (inc/"assert.h").write_text("#pragma once\n#include <cassert>\n#define assert_true(x) assert(x)\n#define assert_unhandled_case(x) assert(false)\n")
        (inc/"types.h").write_text("#pragma once\n#include <cstdint>\n#include <cstddef>\nnamespace rex { template<class T> T byte_swap(T v) { static_assert(sizeof(T)==4); return __builtin_bswap32(v); } }\n")
        harness=r'''
#include <rex/memory/ring_buffer.h>
#include <array>
#include <cassert>
#include <cstring>
#include <iostream>
#include <vector>
#define SCOPE_profile_cpu_f(x) ((void)0)
using rex::memory::RingBuffer;
namespace memory = rex::memory;
namespace xenos { enum class ShaderType : uint32_t { kVertex=0,kPixel=1 }; }
struct CommandProcessor {
  int calls=0, handle=0;
  int* active_vertex_shader_=nullptr;
  int* active_pixel_shader_=nullptr;
  std::vector<uint32_t> got;
  int* LoadShader(xenos::ShaderType, uint32_t, const uint32_t* data, uint32_t count) {
    ++calls; got.clear(); if(count) got.assign(data,data+count); return &handle;
  }
  bool ExecutePacketType3_IM_LOAD_IMMEDIATE(RingBuffer*,uint32_t,uint32_t);
};
''' + source[start:end] + r'''
static void put(std::array<uint32_t,16>& buf, unsigned i, uint32_t guest) {
  buf[i%buf.size()] = __builtin_bswap32(guest);
}
static void test(unsigned offset, unsigned type, unsigned count, unsigned declared,
                 unsigned available, unsigned start, bool ok) {
  std::array<uint32_t,16> buf{};
  put(buf,offset,type); put(buf,offset+1,(start<<16)|declared);
  for(unsigned i=0;i<5;++i)put(buf,offset+2+i,0x10203040+i);
  RingBuffer reader(reinterpret_cast<uint8_t*>(buf.data()),sizeof(buf));
  reader.set_read_offset(offset*4);
  reader.set_write_offset((offset+available)*4);
  CommandProcessor proc;
  const bool result=proc.ExecutePacketType3_IM_LOAD_IMMEDIATE(&reader,0,count);
  assert(result==ok);
  assert(proc.calls==int(ok));
  if(ok) {
    assert(proc.got.size()==declared);
    for(unsigned i=0;i<declared;++i) assert(proc.got[i]==__builtin_bswap32(0x10203040+i));
    assert(reader.read_offset()==((offset+count)*4)%sizeof(buf));
    assert(reader.read_count()==(available-count)*4);
    assert(type==0 ? proc.active_vertex_shader_==&proc.handle : proc.active_pixel_shader_==&proc.handle);
  }
}
int main(){
  test(2,0,5,3,5,0,true);
  test(12,1,5,3,5,0,true);
  test(15,0,5,3,5,0,true);
  test(11,0,5,3,6,0,true);
  test(1,1,2,0,2,0,true);
  test(2,0,1,0,1,0,false);
  test(2,0,5,3,4,0,false);
  test(2,0,5,4,5,0,false);
  test(2,0,5,2,5,0,false);
  test(2,0,5,3,5,1,false);
  test(2,3,5,3,5,0,false);
  std::cout<<"11 immediate shader packet cases passed\n";
}
'''
        (d/"test.cpp").write_text(harness)
        subprocess.run(["g++","-std=c++23","-Wall","-Wextra","-Wno-unused-parameter","-fsanitize=undefined","-fno-sanitize-recover=all","-I"+str(d/"inc"),str(sdk/"src/core/ring_buffer.cpp"),str(d/"test.cpp"),"-o",str(d/"test")],check=True)
        subprocess.run([str(d/"test")],check=True)
if __name__=="__main__": main()
