#pragma once
#include <array>
#include <cstdint>

// Snapshot-only kernel. Indices are 1..count; bit zero represents index one.
// Callers own graph and output buffers until all workers have joined.
namespace living_zone {
constexpr unsigned Max = 32;
struct Graph {
    std::uint32_t bank{}, gateway{}, weak{};
    std::array<std::array<unsigned, Max>, Max+1> links{};
    std::array<unsigned, Max+1> degree{};
    unsigned count{};
    bool append(unsigned a, unsigned b) noexcept {
        if (!a || !b || a>count || b>count || count>Max || degree[a]>=Max) return false;
        links[a][degree[a]++]=b;
        return true;
    }
};
struct Query {
    unsigned origin{}, radio{};
    std::uint32_t down{};
    bool storm{};
};
struct Result {
    bool zone{};
    std::uint64_t bank{}, gateway{};
    bool operator==(const Result& r) const noexcept {
        return zone==r.zone && bank==r.bank && gateway==r.gateway;
    }
};
inline std::uint32_t mask(unsigned k) noexcept { return std::uint32_t(1)<<(k-1); }
// At most seven relays, six bits per relay. Zero means unreachable.
inline Result solve(const Graph& g, Query q) noexcept {
    Result out;
    if (!q.origin || q.origin>g.count || g.count>Max || q.storm || q.radio>3) return out;
    auto first = mask(q.origin);
    if ((first&q.down) && !q.radio) return out;
    out.zone=true;
    const unsigned limit = (first&g.weak ? 1u : 3u)+q.radio;
    std::uint32_t seen = q.down|first;
    struct Step { unsigned k, distance; std::uint64_t path; };
    Step queue[Max];
    queue[0]={q.origin,0,q.origin};
    unsigned tail=1;
    for (unsigned i=0;i<tail;++i) {
        const auto p=queue[i];
        const auto bit=mask(p.k);
        if (!(q.down&bit)) {
            if (!out.bank && (g.bank&bit)) out.bank=p.path;
            if (!out.gateway && p.distance<limit && (g.gateway&bit)) out.gateway=p.path;
            if (out.bank && out.gateway) break;
        }
        if (p.distance==limit) continue;
        for (unsigned j=0;j<g.degree[p.k];++j) {
            unsigned k=g.links[p.k][j];
            if (seen&mask(k)) continue;
            seen|=mask(k);
            queue[tail++]={k,p.distance+1,(p.path<<6)|k};
        }
    }
    return out;
}
}
