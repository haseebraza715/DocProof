# Legacy fixture demonstration

`latest.json` and `latest.md` are byte-for-byte copies of the tracked reports at base revision 33a3811. They used the old scorer, hand-written outputs and unequal RAW/OPT inputs. No model was called. Their model name is old requested configuration, not an executed model.

The original inputs remain in `data/raw_doc.txt`, `data/opt_doc.json`, `data/task.txt`, and `data/benchmarks/k8s_deployment/`. Original Notion outputs remain in `data/sample_outputs/`. These files are preserved, including the answer examples and literal backslash-n in Notes.

Current corrected Notion outputs are separate under `data/fixtures/v2/notion_create_page/`. Kubernetes output files are unchanged. Current scoring contract v2 adds mandatory failures, fixes type checks and checks explicit namespace. See the [current offline result](../../../../docs/OFFLINE_RESULT_V2.md).

Re-rendering historical JSON only evaluates its old aggregate thresholds. It does not apply new checks to stored completions. Reproduction of legacy scores requires the old scorer at 33a3811, not the current candidate.
