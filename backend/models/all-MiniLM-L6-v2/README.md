# all-MiniLM-L6-v2 (int8 ONNX)

The embedding model used for document search. It ships with the source code, so
search works offline and nothing is downloaded.

- Origin: `sentence-transformers/all-MiniLM-L6-v2` by Nils Reimers and Iryna Gurevych, Apache-2.0 (see LICENSE)
- Export: `Xenova/all-MiniLM-L6-v2`, `onnx/model_quantized.onnx`
- Obtained from the npm package `@ryanstark24/sfgraph-models` 1.10.0; the weights are byte-identical in
  the independently published `@clay-design-system/embeddings` 0.24.1
- 384 dimensions, 256 tokens, trained mainly on English text
- The backend checks the SHA-256 of `model.onnx` before loading it
