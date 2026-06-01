// Usage (dynamic):

#include "StreamingTriangle.h"

namespace gbbs {
template <class Graph>
double LDS_runner(Graph& G, commandLine P) {
  assert(P.getOption("-s"));

  // Load dynamic graph options
  const std::string kInputFlag{"-i"};
  size_t multiplier = P.getOptionLongValue("-mult", 5);
  size_t trials = P.getOptionLongValue("-trials", 10);
  size_t sample_size = P.getOptionLongValue("-sample_size", 1);
  size_t num_vertices = P.getOptionLongValue("-num_verts", 1);
  size_t minimum_sample = P.getOptionLongValue("-minimum_sample", 1);
  double error = P.getOptionDoubleValue("-error", 1.1);
  double percent = P.getOptionDoubleValue("-percent", 1.1);
  const char* const input_file{P.getOptionValue(kInputFlag)};
  bool random_stream = P.getOptionValue("-rand");
  bool random_trial = P.getOptionValue("-rand_trial");

  // Load the dynamic graph
  using W = typename Graph::weight_type;
  bool use_dynamic = (input_file && input_file[0]);
  BatchDynamicEdges<W> batch_edge_list = use_dynamic ?
    read_batch_dynamic_edge_list<W>(input_file) : BatchDynamicEdges<W>{};

  // Run StreamingTriangle
  ApproximateTriangles(batch_edge_list, multiplier, percent, trials, P, num_vertices,
          error, minimum_sample, random_stream, sample_size, random_trial);

  return 0;
}
}  // namespace gbbs

generate_symmetric_main(gbbs::LDS_runner, false);
