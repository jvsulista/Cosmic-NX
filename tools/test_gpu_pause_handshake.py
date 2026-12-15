#!/usr/bin/env python3
"""Host regression for CP pause/resume. Mock only the worker queue and event."""
import argparse, pathlib, subprocess, tempfile

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--sdk",type=pathlib.Path,required=True)
    a=p.parse_args()
    cpp=(a.sdk/"src/graphics/command_processor.cpp").read_text()
    header=(a.sdk/"include/rex/graphics/command_processor.h").read_text()
    start=header.index("  struct PauseRequest ")
    fields=header[start:header.index("#else",start)]
    def section(a,b):
        start=cpp.index(a)
        return cpp[start:cpp.index(b,start)]
    methods=section("void CommandProcessor::Shutdown()", "void CommandProcessor::InitializeShaderStorage(")+section("void CommandProcessor::Pause()", "bool CommandProcessor::Save(")
    code=r"""
#include <atomic>
#include <cassert>
#include <condition_variable>
#include <functional>
#include <future>
#include <iostream>
#include <memory>
#include <mutex>
#include <queue>
#include <thread>
#include <chrono>
#define REX_PLATFORM_SWITCH 1
#define REXGPU_ERROR(...) ((void)0)
using namespace std::chrono_literals;
namespace system_mock {
struct XThread {
 static bool IsInThread(XThread*) {return false;}
 void Wait(int,int,int,void*) {}
};
}
#define system system_mock
struct Event { void Set(){} };
struct CommandProcessor {
 std::atomic<bool> worker_running_{true};
 std::unique_ptr<system::XThread> worker_thread_=std::make_unique<system::XThread>();
 std::unique_ptr<Event> write_ptr_index_event_=std::make_unique<Event>();
 std::mutex queue_mutex;
 std::condition_variable queue_cv;
 std::queue<std::function<void()>> queue;
""" + fields + r"""
 void CallInThread(std::function<void()> f){
   {std::lock_guard<std::mutex> lock(queue_mutex);queue.push(std::move(f));}
   queue_cv.notify_one();
 }
 std::function<void()> pop(){
   std::unique_lock<std::mutex> lock(queue_mutex);
   assert(queue_cv.wait_for(lock,2s,[&]{return !queue.empty();}));
   auto f=std::move(queue.front());queue.pop();return f;
 }
 bool is_paused(){return paused_.load();}
 void Shutdown();void Pause();void Resume();
};
""" + methods + r"""
void done(std::future<void>& f){assert(f.wait_for(2s)==std::future_status::ready);f.get();}
auto pause(CommandProcessor& cp){return std::async(std::launch::async,[&]{cp.Pause();});}
auto run(std::function<void()> f){return std::async(std::launch::async,std::move(f));}
int main(){
 unsigned tests=0;
 {CommandProcessor cp;auto p=pause(cp);auto f=cp.pop();
  assert(!cp.is_paused());auto w=run(std::move(f));done(p);
  assert(cp.is_paused());assert(w.wait_for(0ms)!=std::future_status::ready);
  cp.Resume();done(w);assert(!cp.is_paused());++tests;}
 {CommandProcessor cp;auto p=pause(cp);auto f=cp.pop();
  cp.Resume();done(p);auto w=run(std::move(f));done(w);assert(!cp.is_paused());++tests;}
 {CommandProcessor cp;auto p=pause(cp);auto old=cp.pop();cp.Resume();done(p);
  auto p2=pause(cp);auto fresh=cp.pop();auto w=run(std::move(old));done(w);
  assert(!cp.is_paused());auto w2=run(std::move(fresh));done(p2);
  assert(cp.is_paused());cp.Resume();done(w2);++tests;}
 {CommandProcessor cp;auto p=pause(cp);auto f=cp.pop();auto p2=pause(cp);
  assert(p2.wait_for(10ms)!=std::future_status::ready);
  auto w=run(std::move(f));done(p);done(p2);assert(cp.is_paused());
  cp.Resume();done(w);++tests;}
 {CommandProcessor cp;auto p=pause(cp);auto f=cp.pop();cp.Shutdown();
  done(p);auto w=run(std::move(f));done(w);assert(!cp.is_paused());++tests;}
 {CommandProcessor cp;auto p=pause(cp);auto w=run(cp.pop());done(p);
  cp.Shutdown();done(w);assert(!cp.is_paused());++tests;}
 {CommandProcessor cp;for(unsigned i=0;i<100;++i){
  auto p=pause(cp);auto w=run(cp.pop());done(p);cp.Resume();cp.Resume();done(w);
  assert(!cp.is_paused());}++tests;}
 std::cout<<tests<<" GPU pause/resume cases passed\n";
}
"""
    with tempfile.TemporaryDirectory() as tmp:
        d=pathlib.Path(tmp)
        (d/"test.cpp").write_text(code)
        subprocess.run(["g++","-std=c++23","-pthread","-fsanitize=undefined","-fno-sanitize-recover=all",str(d/"test.cpp"),"-o",str(d/"test")],check=True)
        subprocess.run([str(d/"test")],check=True,timeout=20)
if __name__=="__main__":main()
