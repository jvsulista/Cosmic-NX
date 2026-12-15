#!/usr/bin/env python3
"""Test the actual startup trace buffer with concurrent producers and one consumer."""
import argparse
import pathlib
import subprocess
import tempfile

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sdk", type=pathlib.Path, required=True)
    sdk = p.parse_args().sdk.resolve()
    code = r"""
#include <rex/ui/switch_boot_trace.h>
#include <cassert>
#include <iostream>
#include <set>
#include <string>
#include <thread>
#include <vector>
using rex::ui::boot_trace::Buffer;
int main() {
  unsigned tests=0;
  {
    Buffer b; char out[256];
    assert(b.Drain(out,sizeof(out))==0); ++tests;
    assert(!b.Record("") && !b.Record(std::string(129,'a'))); ++tests;
    assert(b.Record("first\n") && b.Record("second\n"));
    assert(b.Drain(out,5)==0);
    auto n=b.Drain(out,6); assert(std::string(out,n)=="first\n"); ++tests;
    n=b.Drain(out,sizeof(out)); assert(std::string(out,n)=="second\n");
    assert(b.Drain(out,sizeof(out))==0); ++tests;
  }
  {
    Buffer b; char out[128]; std::string full(128,'x');
    for (unsigned i=0;i<Buffer::kCapacity;++i) assert(b.Record(full));
    assert(!b.Record("overflow")); ++tests;
    for (unsigned i=0;i<Buffer::kCapacity;++i) {
      auto n=b.Drain(out,sizeof(out)); assert(n==128 && std::string(out,n)==full);
    }
    assert(!b.Record("no reuse") && b.Drain(out,sizeof(out))==0); ++tests;
  }
  for(unsigned round=0;round<20;++round) {
    Buffer b; std::atomic<unsigned> done{0}; std::vector<std::thread> workers;
    for(unsigned t=0;t<8;++t) workers.emplace_back([&,t]{
      for(unsigned i=0;i<100;++i)
        assert(b.Record(std::to_string(t*100+i)+"\n"));
      ++done;
    });
    std::string all; char out[113];
    while(done.load()!=8) {
      auto n=b.Drain(out,sizeof(out)); all.append(out,n);
      std::this_thread::yield();
    }
    for(auto& w:workers) w.join();
    while(auto n=b.Drain(out,sizeof(out))) all.append(out,n);
    std::set<unsigned> seen;
    size_t start=0;
    while(start<all.size()) {
      auto end=all.find('\n',start); assert(end!=std::string::npos);
      unsigned id=std::stoul(all.substr(start,end-start));
      assert(id<800 && seen.insert(id).second); start=end+1;
    }
    assert(seen.size()==800); ++tests;
  }
  std::cout<<tests<<" startup trace cases passed\n";
}
"""
    with tempfile.TemporaryDirectory() as tmp:
        d=pathlib.Path(tmp)
        (d/"test.cpp").write_text(code)
        subprocess.run(["g++","-std=c++23","-pthread","-fsanitize=undefined","-fno-sanitize-recover=all","-I"+str(sdk/"include"),str(d/"test.cpp"),"-o",str(d/"test")],check=True)
        subprocess.run([str(d/"test")],check=True,timeout=15)
if __name__=="__main__":main()
