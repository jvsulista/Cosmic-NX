#!/usr/bin/env python3
"""Exercise the actual patched Suspend/Resume methods with mocked Horizon calls."""
import argparse, pathlib, subprocess, tempfile

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sdk", type=pathlib.Path, required=True)
    source=(p.parse_args().sdk/"src/core/threading_posix.cpp").read_text()
    start=source.index("  bool Resume(uint32_t*")
    methods=source[start:source.index("  void Terminate(",start)]
    code=r'''
#include <atomic>
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <iostream>
#include <mutex>
#include <thread>
#include <pthread.h>
#define __SWITCH__ 1
std::atomic<int> pauses{0}, resumes{0};
std::atomic<bool> physical{false}, fail_pause{false}, fail_resume{false}, delay_pause{false}, in_pause{false};
int RexSwitchPauseThread(pthread_t) {
  ++pauses;
  in_pause=true;
  if(delay_pause) std::this_thread::sleep_for(std::chrono::milliseconds(20));
  if(fail_pause) return 1;
  physical=true;
  return 0;
}
int RexSwitchResumeThread(pthread_t) {
  ++resumes;
  if(fail_resume) return 1;
  physical=false;
  return 0;
}
struct Probe {
 enum class State {kRunning,kSuspended,kFinished};
 pthread_t thread_ = pthread_self();
 State state_=State::kRunning;
 uint32_t suspend_count_=0;
 bool native_paused_=false;
 std::mutex state_mutex_;
 std::condition_variable state_signal_;
 void WaitStarted(){}
''' + methods + r'''
 unsigned count(){std::lock_guard<std::mutex> l(state_mutex_);return suspend_count_;}
};
void reset(){pauses=0;resumes=0;physical=false;fail_pause=false;fail_resume=false;delay_pause=false;in_pause=false;}
int main(){
 int tests=0;
 std::thread target([]{std::this_thread::sleep_for(std::chrono::seconds(2));});
 auto ext=[&]{auto *p=new Probe;p->thread_=target.native_handle();return p;};
 {reset();auto p=ext(); uint32_t prev=99;assert(p->Suspend(&prev)&&prev==0);
 assert(p->Suspend(&prev)&&prev==1);assert(pauses==1&&physical);
 assert(p->Resume(&prev)&&prev==2&&physical);assert(resumes==0);
 assert(p->Resume(&prev)&&prev==1&&!physical);assert(resumes==1&&p->count()==0);delete p;++tests;}
 {reset();auto p=ext();fail_pause=true;assert(!p->Suspend());assert(p->count()==0&&!physical);delete p;++tests;}
 {reset();auto p=ext();assert(p->Suspend());fail_resume=true;assert(!p->Resume());assert(p->count()==1&&physical);fail_resume=false;assert(p->Resume()&&!physical);delete p;++tests;}
 {reset();auto p=ext();p->state_=Probe::State::kSuspended;p->suspend_count_=1;
 assert(p->Resume());assert(resumes==0&&pauses==0&&p->count()==0);delete p;++tests;}
 {reset();Probe p;std::atomic<bool> ready=false, returned=false;
 std::thread t([&]{p.thread_=pthread_self();ready=true;assert(p.Suspend());returned=true;});
 while(!ready||p.count()!=1)std::this_thread::yield();
 assert(!returned);assert(p.Suspend());assert(p.count()==2&&pauses==0);
 assert(p.Resume());assert(!returned);assert(p.Resume());t.join();
 assert(returned&&resumes==0&&p.count()==0);++tests;}
 {reset();auto p=ext();delay_pause=true;
 std::thread a([&]{assert(p->Suspend());});
 while(!in_pause)std::this_thread::yield();
 std::thread b([&]{assert(p->Resume());});
 a.join();b.join();assert(!physical&&p->count()==0&&resumes==1);delete p;++tests;}
 {reset();auto p=ext();p->state_=Probe::State::kFinished;assert(!p->Suspend());assert(pauses==0);delete p;++tests;}
 target.join();std::cout<<tests<<" suspension cases passed\n";
}
'''
    with tempfile.TemporaryDirectory() as tmp:
        d=pathlib.Path(tmp)
        (d/"test.cpp").write_text(code)
        subprocess.run(["g++","-std=c++23","-pthread","-fsanitize=undefined","-fno-sanitize-recover=all",str(d/"test.cpp"),"-o",str(d/"test")],check=True)
        subprocess.run([str(d/"test")],check=True,timeout=10)
if __name__=="__main__":
    main()
