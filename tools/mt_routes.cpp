#define NOMINMAX
#include <windows.h>
#include <memory>
#include <algorithm>
#include <atomic>
#include <chrono>
#include <fstream>
#include <iostream>
#include <set>
#include <vector>
#include "../native/relay_routes.hpp"
template<class T> using xalloc=std::allocator<T>;
#define IC inline
#include "_thread_types.h"

using namespace living_zone;
using Clock=std::chrono::steady_clock;

int main() {
    std::ifstream in("routes.txt");
    Graph graph;
    unsigned edges=0;
    if (!(in>>graph.count>>edges>>graph.bank>>graph.gateway>>graph.weak)
        || graph.count!=24 || edges>Max*Max) return 1;
    for(unsigned i=0;i<edges;++i) {
        unsigned a,b;
        if (!(in>>a>>b) || !graph.append(a,b) || !graph.append(b,a)) return 2;
    }
    std::vector<Query> jobs;
    std::vector<Result> expected;
    Query q;
    Result r;
    while (in>>q.origin>>q.radio>>q.down>>q.storm>>r.zone>>r.bank>>r.gateway) {
        if (!q.origin || q.origin>graph.count || q.radio>3 || jobs.size()>=500000) return 3;
        jobs.push_back(q);
        expected.push_back(r);
    }
    if (!in.eof() || jobs.size()!=193536) return 4;
    const int count=static_cast<int>(jobs.size());
    const int grain=128;
    const int chunks=(count+grain-1)/grain;
    auto run=[&](int mode) {
        std::vector<Result> output(count);
        std::vector<DWORD> threads(chunks),cpus(chunks);
        auto chunk=[&](int c) {
            threads[c]=GetCurrentThreadId();
            cpus[c]=GetCurrentProcessorNumber();
            for(int i=c*grain;i<std::min(count,(c+1)*grain);++i)
                output[i]=solve(graph,jobs[i]);
        };
        auto t=Clock::now();
        if (mode==0) for(int i=0;i<chunks;++i) chunk(i);
        else if (mode==1) xr_parallel_for(0,chunks,chunk);
        else {
            xr_task_group group;
            for(int lane=0;lane<64;++lane)
                group.run([&,lane](){for(int i=lane;i<chunks;i+=64) chunk(i);});
            group.wait();
        }
        const auto ms=std::chrono::duration<double,std::milli>(Clock::now()-t).count();
        if (output!=expected) return false;
        std::set<DWORD> pool(threads.begin(),threads.end()),seen(cpus.begin(),cpus.end());
        std::cout<<mode<<" "<<count<<" "<<pool.size()<<" "<<seen.size()<<" "<<ms<<"\n";
        return true;
    };
    for(int i=0;i<5;++i) for(int mode=0;mode<3;++mode) if (!run(mode)) return 5;
    return 0;
}
