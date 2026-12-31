// Standalone Windows probe. The user supplies the pinned xrCore header.
// No game import, frame loop, renderer, affinity overrides or Lua callbacks.
#define NOMINMAX
#include <windows.h>
#include <memory>
#include <array>
#include <vector>
#include <cstdint>
#include <cstdio>
#include <chrono>
#include <set>
template<class T> using xalloc = std::allocator<T>;
#define IC inline
#include "_thread_types.h"

namespace {
constexpr int N = 2048;
using Data = std::array<std::uint32_t, N>;
using Clock = std::chrono::steady_clock;
struct Probe {
    Data data{}, thread{}, cpu{};
    std::atomic<int> active{0}, peak{0};
    void work(int i) {
        const auto count = ++active;
        auto old = peak.load();
        while (count > old && !peak.compare_exchange_weak(old, count)) {}
        thread[i] = GetCurrentThreadId();
        cpu[i] = GetCurrentProcessorNumber();
        // Independent, repeatable integer workloads with no shared writes.
        std::uint32_t x = 1u + i;
        for (int j = 0; j < 64000; ++j) {
            x = x * 1664525u + 1013904223u;
            x ^= x >> 13;
        }
        data[i] = x;
        --active;
    }
};
double cpu_ms() {
    FILETIME creation, exit, kernel, user;
    if (!GetProcessTimes(GetCurrentProcess(), &creation, &exit, &kernel, &user)) return 0;
    auto ticks=[](FILETIME f) {
        return (std::uint64_t(f.dwHighDateTime)<<32) | f.dwLowDateTime;
    };
    return double(ticks(kernel)+ticks(user))/10000.0;
}
int report(const char* name, const Probe &p, const Data &expected, double ms, double before) {
    const double ratio=(cpu_ms()-before)/ms;
    std::set<DWORD> threads(p.thread.begin(),p.thread.end());
    std::set<DWORD> seen(p.cpu.begin(),p.cpu.end());
    DWORD bytes=0;
    GetLogicalProcessorInformationEx(RelationProcessorCore,nullptr,&bytes);
    std::vector<unsigned char> data(bytes);
    int cores=0;
    if (!GetLogicalProcessorInformationEx(RelationProcessorCore,
            reinterpret_cast<PSYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX>(data.data()),&bytes)) return 3;
    for (DWORD i=0; i<bytes; ) {
        auto entry = reinterpret_cast<PSYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX>(data.data()+i);
        if (!entry->Size) return 4;
        const auto& group = entry->Processor.GroupMask[0];
        for (auto index:seen) {
            if (group.Group==0 && index<64 && ((group.Mask>>index)&1)) {++cores;break;}
        }
        i+=entry->Size;
    }
    const bool match = p.data==expected && p.active==0;
    printf("%s %zu %zu %d %d %.3f %.2f %d\n",name,threads.size(),seen.size(),cores,p.peak.load(),ms,ratio,int(match));
    return match ? 0 : 2;
}
}
int main() {
    if (GetActiveProcessorGroupCount()!=1) return 5;
    Probe serial;
    auto before=cpu_ms();
    const auto t=Clock::now();
    for(int i=0;i<N;++i) serial.work(i);
    const auto milliseconds=[](Clock::time_point start) {
        return std::chrono::duration<double,std::milli>(Clock::now()-start).count();
    };
    if (report("serial",serial,serial.data,milliseconds(t),before)) return 1;
    const auto parallel_cpu=cpu_ms();
    const auto parallel_wall=Clock::now();
    for(int pass=0;pass<8;++pass) {
        Probe a,b;
        before=cpu_ms();
        auto start=Clock::now();
        xr_parallel_for(0,N,[&a](int i){a.work(i);});
        if(report("xr_parallel_for",a,serial.data,milliseconds(start),before)) return 2;
        before=cpu_ms();
        start=Clock::now();
        xr_task_group group;
        for(int lane=0;lane<64;++lane)
            group.run([&b,lane](){for(int i=lane;i<N;i+=64)b.work(i);});
        group.wait();
        if(report("xr_task_group",b,serial.data,milliseconds(start),before)) return 3;
    }
    printf("combined %.2f %.2f\n",milliseconds(parallel_wall),cpu_ms()-parallel_cpu);
    return 0;
}
