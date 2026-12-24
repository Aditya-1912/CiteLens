# Attribution and scope

The benchmark uses 60 English HTTP response status pages by MDN contributors. Each ID, raw link, upstream revision, retrieval date, file checksum and license link appears in [the manifest](../data/manifest/mdn.json). Publication dates are unknown. No physical pagination applies. See [MDN licensing](https://github.com/mdn/content/blob/bf3ae29c839071db41d54ba917e01b5571a809fc/LICENSE.md). Prose excerpts, adaptations, included labels and reports based on them are shared under [CC BY-SA 2.5](https://creativecommons.org/licenses/by-sa/2.5/). The parser normalizes whitespace and excerpts passages. Example HTTP fields are quoted from MDN examples subject to the linked code-example terms. Source files are fetched separately. Use the id in the manifest to find the contributor history on GitHub.

Weights are downloaded separately and are never packaged. See [revision and file hashes](../configs/models.json). Inference uses converted quantized graphs, which may differ from full precision.

| Upstream model | Use | Distribution |
| --- | --- | --- |
| [BAAI/bge-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5) | Semantic boundaries and dense baseline | Xenova/bge-small-en-v1.5 |
| [intfloat/e5-small-v2](https://huggingface.co/intfloat/e5-small-v2) | Dense search | Xenova/e5-small-v2 |
| [cross-encoder/ms-marco-MiniLM-L-6-v2](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L-6-v2) | Small CPU reranker in place of BGE base | Xenova/ms-marco-MiniLM-L-6-v2 |
| [deepset/tinyroberta-squad2](https://huggingface.co/deepset/tinyroberta-squad2) | Extractive QA, CC BY 4.0, trained with 384-token windows | onnx-community/tinyroberta-squad2-ONNX |

The zero-cost scope is private local study. Check the terms of dependencies including PyMuPDF (AGPL or commercial) before redistribution or hosting. This project does not grant rights to user uploads.
