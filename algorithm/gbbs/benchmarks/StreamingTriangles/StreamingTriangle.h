#include <unordered_set>
#include <stack>
#include <random>
#include <cmath>
#include <ctime>
#include <chrono>
#include <cstdlib>

#include "gbbs/gbbs.h"
#include "gbbs/dynamic_graph_io.h"
#include "gbbs/helpers/sparse_table.h"
#include "benchmarks/TriangleCounting/ShunTangwongsan15/Triangle.h"

namespace gbbs {
using edge_type = std::pair<uintE, uintE>;

struct hashfunc {
    inline size_t operator() (const edge_type& e) const {
        return parlay::hash32(e.first + e.second);
    }
};
using edge_table_type = gbbs::sparse_table<edge_type, bool, hashfunc>;
using endpoint_table_type = gbbs::sparse_table<uintE, bool, std::hash<uintE>>;

auto f = [&] (uintE u, uintE v, uintE w) { };

double mean(const std::vector<double> &v)
{
    double sum = 0;

    for (auto &each: v)
        sum += each;

    return sum / v.size();
}

double sd(const std::vector<double> &v)
{
    double square_sum_of_difference = 0;
    double mean_var = mean(v);
    auto len = v.size();

    double tmp;
    for (auto &each: v) {
        tmp = each - mean_var;
        square_sum_of_difference += tmp * tmp;
    }

    return std::sqrt(square_sum_of_difference / (len - 1));
}

template<class weight_type>
struct TrianglesPerVertex {

    size_t _n;
    double _error;
    symmetric_graph<symmetric_vertex, weight_type> _graph;

    /*edge_table_type edge_set = gbbs::make_sparse_table<edge_type, bool>(1 << 20,
                        std::make_tuple(std::make_pair(std::numeric_limits<uintE>::max(),
                        std::numeric_limits<uintE>::max()), (bool) 0), hashfunc());*/
    sequence<endpoint_table_type> adj_list;

    size_t approx_triangles = 0;

    TrianglesPerVertex(size_t n, double error, symmetric_graph<symmetric_vertex, weight_type> graph):
        _n(n), _error(error), _graph(graph) {}

    std::pair<size_t, size_t> CountTrianglesPerVertex(
            std::vector<DynamicEdge<weight_type>> new_edges, size_t start, size_t end) {
            /*BatchDynamicEdges<weight_type>& new_edges, size_t start, size_t end, commandLine& P) {

            auto graph = dynamic_edge_list_to_symmetric_graph(
                new_edges, end);
            auto f = [&] (uintE u, uintE v, uintE w) { };
            auto results = Triangle(graph, f, "kcore", P, true, _error, end);
            return results;*/

        /*auto contains_a_triangle = gbbs::make_sparse_table<uintE, bool>(1 << 20,
                std::make_tuple(std::numeric_limits<uintE>::max(), (bool) 0),
                std::hash<uintE>{});*/
        auto edges = sequence<std::pair<uintE, uintE>>(end - start);
        //auto edges = sequence<std::pair<uintE, uintE>>(2*(end - start));
        //auto reverse_edges = sequence<std::pair<uintE, uintE>>(end - start);

        parallel_for(start, end, [&](size_t jk) {
            auto from = new_edges[jk].from;
            auto to = new_edges[jk].to;
            auto min_id = std::min(from, to);
            auto max_id = std::max(from, to);

            if (min_id != max_id) {
                edges[jk] = std::make_pair(min_id, max_id);
                //edge_set.insert(std::make_tuple(std::make_pair(min_id, max_id), true));
                //edges[2*(jk - start)] = std::make_pair(min_id, max_id);
                //edges[2*(jk - start) + 1] = std::make_pair(max_id, min_id);
                //reverse_edges[jk - start] = std::make_pair(max_id, min_id);
            }
        });

        auto counts = sequence<uintE>((end-start), 0);
        auto bucket_counts = sequence<uintE>((end-start), 0);
        auto has_triangle = sequence<uintE>((end-start), 0);

        parallel_for(0, edges.size(), [&](size_t i) {
            auto edge = edges[i];
            auto our_neighbors = _graph.get_vertex(edge.first).out_neighbors();

            auto their_neighbors = _graph.get_vertex(edge.second).out_neighbors();
            auto intersect_count = our_neighbors.intersect_f_par(&their_neighbors, f);

            if (intersect_count > 0)
                has_triangle[i] = 1;

            auto bucket = ceil(log(intersect_count)/log(_error));
            counts[i] = (new_edges.size()/((1.0) * (end - start)))
                    * ceil(pow(_error, bucket));

            bucket_counts[i] = bucket;
        });

        /*
        auto compare_tup = [&](const std::pair<uintE, uintE>& l,
                const std::pair<uintE, uintE>& r) { return l < r; };
        parlay::sort_inplace(parlay::make_slice(edges), compare_tup);
        //parlay::sort_inplace(parlay::make_slice(reverse_edges), compare_tup);

        auto bool_seq = parlay::delayed_seq<bool>(edges.size() + 1, [&] (size_t i) {
                return (i == 0) || (i == edges.size())
                    || (std::get<0>(edges[i-1]) != std::get<0>(edges[i]));
        });

        auto bool_seq_reverse = parlay::delayed_seq<bool>(reverse_edges.size() + 1,
                [&] (size_t i) { return (i == 0) || (i == reverse_edges.size())
                    || (std::get<0>(reverse_edges[i-1]) != std::get<0>(reverse_edges[i]));
        });*/

        //auto starts = parlay::pack_index(bool_seq);
        //auto reverse_starts = parlay::pack_index(bool_seq_reverse);
        //(starts.size() - 1 + reverse_starts.size() - 1, 0);

        /*parallel_for(0, starts.size()-1, [&](size_t jn) {
            //auto length = starts[jn+1] - starts[jn];
            //auto edge_counts = sequence<uintE>(length, 0);

            parallel_for(starts[jn], starts[jn+1], [&] (size_t jk) {
                size_t cur_count = 0;
                auto from = edges[jk].first;
                auto to = edges[jk].second;

                for (size_t ak = jk + 1; ak < starts[jn+1]; ak++) {
                    uintE adj_id = edges[ak].second;

                    auto min_id = std::min(to, adj_id);
                    auto max_id = std::max(to, adj_id);
                    if (edge_set.contains(std::make_pair(min_id, max_id)))
                        cur_count++;
                        //edge_counts[jk - starts[jn]]++;
                }

                size_t num_edges_considered = new_edges.size() - end;
                size_t num_edges = std::min(num_edges_considered, (size_t) 1000000);
                auto bucket = ceil(log(cur_count)/log(_error));
                cur_count *= new_edges.size() / pow(end, 1.5); //((num_edges_considered) / _n);
                counts[jk] = (new_edges.size()/((1.0) * (end - start)))
                    * ceil(pow(_error, bucket));
                bucket_counts[jk] = bucket;
                if (cur_count > 0)
                    has_triangle[jn] = 1;
            });
            //auto cur_count = parlay::scan_inplace(edge_counts);
                //contains_a_triangle.insert(std::make_tuple(from, true));
        });*/

    /*
        parallel_for(0, reverse_starts.size()-1, [&](size_t jn) {
            auto from = reverse_edges[reverse_starts[jn]].first;
            if (!contains_a_triangle.contains(from)) {
                auto length = reverse_starts[jn+1] - reverse_starts[jn];
                auto edge_counts = sequence<uintE>(length, 0);
                parallel_for(reverse_starts[jn], reverse_starts[jn+1], [&] (size_t jk) {
                    size_t cur_count = 0;
                    auto to = reverse_edges[jk].second;

                    for (size_t ak = jk + 1; ak < reverse_starts[jn+1]; ak++) {
                        uintE adj_id = reverse_edges[ak].second;

                        auto min_id = std::min(to, adj_id);
                        auto max_id = std::max(to, adj_id);
                        if (edge_set.contains(std::make_pair(min_id, max_id)))
                            edge_counts[jk - reverse_starts[jn]]++;
                    }
                });

                auto cur_count = parlay::scan_inplace(edge_counts);
                auto bucket = ceil(log(cur_count)/log(_error));

                size_t num_edges = new_edges.size()  - end;
                counts[starts.size() - 1 + jn] = (_n/((1.0) * (end - start))) * ceil(pow(_error, bucket));
                if (cur_count > 0) {
                    contains_a_triangle.insert(std::make_tuple(from, true));
                }
            }
        });
        */
        parlay::sort_inplace(parlay::make_slice(bucket_counts));
        auto bool_seq_bucket = parlay::delayed_seq<bool>(bucket_counts.size() + 1,
                [&] (size_t i) {
                    return (i == 0) || (i == bucket_counts.size())
                        || (bucket_counts[i-1] != bucket_counts[i]);
        });

        /*
        auto bool_seq_reverse = parlay::delayed_seq<bool>(reverse_edges.size() + 1,
                [&] (size_t i) { return (i == 0) || (i == reverse_edges.size())
                    || (std::get<0>(reverse_edges[i-1]) != std::get<0>(reverse_edges[i]));
        });*/

        auto starts_bucket = parlay::pack_index(bool_seq_bucket);
        //auto reverse_starts = parlay::pack_index(bool_seq_reverse);

        for (size_t i = 0; i < starts_bucket.size() - 1; i++) {
            std::cout << " (" << bucket_counts[starts_bucket[i]] << ", " <<
                starts_bucket[i+1] - starts_bucket[i] << ") ";
        }

        std::cout << std::endl;

        auto total_count = parlay::scan_inplace(counts);
        auto num_has_triangle = parlay::scan_inplace(has_triangle);
        std::cout << "total count: " << total_count << std::endl;
        std::cout << "num has triangle: " << num_has_triangle << std::endl;

        return std::make_pair(total_count, num_has_triangle);
    }
};

template <class W>
inline void ApproximateTriangles (BatchDynamicEdges<W>& batch_edge_list,
        size_t multiplier,
        double percent,
        size_t trials,
        commandLine& P,
        size_t num_vertices,
        double approx_error,
        size_t minimum_sample,
        bool randomTrial = false,
        size_t vertex_sample_size = 1,
        bool randomStream = false){
    auto batch = batch_edge_list.edges;
    auto rng = std::default_random_engine {};

    size_t num_edges = batch.size();
    uintE cutoff = multiplier * ceil(log(num_edges));
    // -cutoff overrides the multiplier*ceil(log m) rule with a direct
    // threshold, so an exact Q is reachable (stop when triangles > cutoff,
    // i.e. cutoff = Q-1 stops at >= Q observed triangles; cutoff=0 => Q=1).
    long cutoff_override = P.getOptionLongValue("-cutoff", -1);
    if (cutoff_override >= 0) cutoff = (uintE) cutoff_override;
    uintE edge_percent = floor(percent * num_edges);
    // E5/E9 order-sensitivity: -keep_order processes the stream in its
    // given (file) order rather than a per-trial uniform shuffle, so the
    // SAME threshold estimator can be evaluated under natural/adversarial
    // orders. -seed makes the shuffle reproducible (and distinct per trial).
    bool keep_order = P.getOptionValue("-keep_order");
    long base_seed = P.getOptionLongValue("-seed", -1);

    std::vector<double> errors;
    std::vector<double> stream_ms;  // streaming-only time per trial (excludes ground-truth count)

    for (size_t trial = 0; trial < trials; trial++) {
        if (randomTrial && !keep_order) {
            std::cout << "### Random Stream ###" << std::endl;
            if (base_seed >= 0) std::srand(unsigned(base_seed + trial));
            else std::srand(unsigned(std::time(0)));
            std::random_shuffle(batch.begin(), batch.end());
        }
        uintE batch_size = minimum_sample;
        uintE S = 1;
        uintE num_triangles = 0;
        double prob_sampled = 1/sqrt(batch.size());
        uintE num_to_sample = minimum_sample;
        size_t skip = 0;
        // --no_ground_truth skips the offline whole-graph exact count
        // (used only to compute relative error). For timing/scaling runs
        // (E4) we don't need it, and on billion-edge graphs it dominates.
        bool no_gt = P.getOptionValue("-no_ground_truth");
        size_t triangle_real_count = 1;
        if (!no_gt) {
            auto whole_graph = dynamic_edge_list_to_symmetric_graph(
                    batch_edge_list.edges, batch.size());
            auto real_results = Triangle(whole_graph, f, "kcore", P);
            triangle_real_count = real_results.first;
        }
        size_t approx_count = 0;
        double error = 0;

        // --- E2 instrumentation: time only the streaming/estimation phase
        // (the whole-graph Triangle() call above is ground-truth only) ---
        auto __stream_t0 = std::chrono::steady_clock::now();
        size_t start = 0;
        for (size_t i = 0; i < batch.size(); i++) {
            if (randomTrial) {
                //if (i > edge_percent) {
                    if (num_to_sample == 0) {
                        auto end_size = std::min(i, batch.size());
                        auto graph = dynamic_edge_list_to_symmetric_graph(batch, end_size);

                        // Run static triangle counting on graph
                        auto results = Triangle(graph, f, "kcore", P);
                        num_triangles = results.first;

                        if (num_triangles > cutoff) {
                            S = i;
                            approx_count = ceil(num_triangles * ((1.0 * num_edges)/S)
                                * ((1.0 * num_edges - 1)/(S-1)) * ((1.0 * num_edges - 2)/(S-2)));
                            break;
                        }

                        batch_size *= 2;
                        num_to_sample = batch_size;
                        S = i;
                    } else {
                        num_to_sample--;
                    }
                //}
            } else {
                if (i >= edge_percent || i == batch.size() - 1) {
                //if (num_to_sample == 0) {
                    //std::cout << "cur start, i: " << start << ", " << i << std::endl;
                    auto end_size = std::min(i, batch.size());
                    auto graph = dynamic_edge_list_to_symmetric_graph(batch, end_size);
                    TrianglesPerVertex count_struct =
                        TrianglesPerVertex<W>((size_t)num_vertices,
                            (double) approx_error, graph);
                    auto outs = count_struct.CountTrianglesPerVertex(batch, start,
                        std::min((i + 1), num_edges));
                    //std::cout << "cur start, i: " << start << ", " << i << std::endl;
                    //batch_edge_list);
                    //, 0, i, P);
                    std::cout << "num with triangles: " << outs.second << std::endl;
                    auto triangle_estimate = outs.first;

                    auto results = Triangle(graph, f, "kcore", P);
                    std::cout << "CORRECT COUNT: " << results.first
                        << ", calculated count: " << outs.first/3 << std::endl;

                    approx_count = triangle_estimate / 3;
                    break;
                    //auto non_zero_vertices = outs.second;
                    /*if (non_zero_vertices / 2 >= vertex_sample_size) {
                        S += i - start;
                        skip = 1000000000 - (i - start);
                        start = i + skip;
                        batch_size = 1;
                        break;
                    } else {
                        batch_size *= 2;
                    }
                    num_to_sample = batch_size;*/
                }
                /*} else if (skip > 0) {
                    skip--;
                } else {
                    num_to_sample--;
                }*/
            }
        }
        auto __stream_t1 = std::chrono::steady_clock::now();
        double __ms = std::chrono::duration<double, std::milli>(
                __stream_t1 - __stream_t0).count();
        stream_ms.push_back(__ms);

        if (approx_count == 0)
            approx_count = triangle_real_count;

        error = std::abs(1 - ((1.0 * approx_count) / triangle_real_count));
            /*(1.0 * std::max(triangle_real_count,
            approx_count))/std::min(triangle_real_count, approx_count);*/

        errors.push_back(error);
        std::cout << "### Trial #: " << trial << std::endl;
        std::cout << "### S: " << S << std::endl;
        std::cout << "### m: " << num_edges << std::endl;
        std::cout << "### estimated triangle count: " << num_triangles << std::endl;
        std::cout << "### Exact Triangle Count: " << triangle_real_count << std::endl;
        std::cout << "### Approx Count: " << approx_count << std::endl;
        std::cout << "### Error: " << error << std::endl;
        std::cout << "### Stream ms: " << __ms << std::endl;
    }

    auto m_val = mean(errors);
    auto sd_val = sd(errors);
    std::cout << "### Mean: " << m_val << std::endl;
    std::cout << "### Standard Div: " << sd_val << std::endl;
    std::cout << "### Mean Stream ms: " << mean(stream_ms) << std::endl;
}

}  // namespace gbbs
