# VAIDH — Backend Artefact Inventory

**Extraction Root:** `backend_data/` (`VAIDH_ARTIFACT_ROOT=backend_data/VAIDH_APP_DATA`)  
**Original Archive:** `VAIDH_BACKEND_COMPLETE_HANDOFF_v1.0.0.zip` (`1,267,831,712` bytes, preserved untouched)  
**Total Entries Extracted:** `123` (`1,886,635,779` bytes uncompressed)  
**SHA-256 Verification:** `120 / 120` manifested files verified (0 failed, 0 missing)  
**Original Task 12 Freeze Report / Artifact Manifest:** **Not found** (confirmed in `PACKAGE_VALIDATION.json`; not fabricated)  

## Runtime ML Note
- Pure-Python integrations (real BM25 scoring over `bm25_tokens.jsonl`, real RRF fusion where paired with exported dense rankings, real knowledge-graph BFS traversal over `graph_nodes.json` + `graph_edges.jsonl`, real PDF streaming, real OCR candidate comparison, real NER entity links, duplicate alias mapping, Client A/B registries, payment comparison, 9 claims, 45 meeting spans, structured minutes, all Task 11 reports) run with **zero external installs**.
- Live neural inference (`models/dense_e5`, `models/selected_reranker`, `models/meeting_classifier`) requires `torch`, `transformers`, `safetensors`, and `numpy`. Until installed, backend reports honest `model_runtime_unavailable` status while serving verified exported rankings (`Q01–Q10`) and saved predictions.

## APP_CONTRACT.json → Backend → Frontend Mapping
| Contract Operation | Actual Source Artefact(s) | Backend Function | Frontend Section |
| --- | --- | --- | --- |
| `list_documents(matter_id)` | `shared_public/data/corpus_documents.jsonl`, `processed_pdf_pages.jsonl`, `matters/<m>/data/processed_pdf_pages.jsonl`, `entity_mentions.jsonl`, `training/duplicate_report.json`, `hindi_contract_act_page2_review.json` | `VaidhService.get_documents` / `get_document_detail` / `get_pdf_file` | Section 2: Document Intelligence |
| `open_source(source_id, version_id, page, offsets, matter_id)` | `shared_public/data/evidence_registry.jsonl`, `matters/<m>/data/evidence_registry.jsonl` | `VaidhService.resolve_source` | Drawer + Section 7: Sources & Audit |
| `search_legal(question, matter_id, filters)` | `shared_public/indexes/bm25_tokens.jsonl`, `passages.jsonl`, `public_queries.jsonl`, `public_query_results.jsonl`, `research_Q09.json`, `matters/matter-a/data/research_Q10.json`, `graph_nodes.json`, `graph_edges.jsonl` | `VaidhService.run_research` | Section 3: Legal Research |
| `resolve_citation(evidence_id, matter_id, offsets)` | `shared_public/data/evidence_registry.jsonl`, `matters/<m>/data/evidence_registry.jsonl` | `VaidhService.resolve_source` | All Citation Buttons + Drawer |
| `get_payment_comparison(matter_id)` | `matters/matter-a/data/current_payment_status.json`, `payment_facts_by_version.json`, `payment_comparison_by_version.csv` | `VaidhService.get_evidence_review` | Section 4: Evidence Review |
| `get_claim_checks(matter_id)` | `matters/matter-a/data/claim_predictions.jsonl`, `claim_metrics.json` | `VaidhService.get_evidence_review` | Section 4: Evidence Review |
| `get_meeting_roles(matter_id)` | `matters/matter-a/meetings/predicted_roles.csv`, `client_a_meeting.txt` | `VaidhService.get_meetings` | Section 5: Meeting Intelligence |
| `get_meeting_minutes(matter_id)` | `matters/matter-a/minutes/structured_minutes.json` | `VaidhService.get_meetings` | Section 5: Meeting Intelligence |
| `get_evaluation_reports()` | `reports/*.json`, `reports/*.csv`, `training/*.csv`, `training/*.json` | `VaidhService.get_evaluation` | Section 6: Evaluation & Dependability |

## Complete File Inventory (120 Manifested Files + 3 Root Metadata Files)
| Relative Path | Size (Bytes) | Component | Loading Method | Section | SHA-256 |
| --- | ---: | --- | --- | --- | --- |
| `VAIDH_APP_DATA/APP_CONTRACT.json` | 2,677 | Package Metadata / Contract | JSON/MD parser | Core Contract | Verified |
| `VAIDH_APP_DATA/README.md` | 3,108 | Package Metadata / Contract | JSON/MD parser | Core Contract | Verified |
| `VAIDH_APP_DATA/matters/matter-a/data/claim_metrics.json` | 870 | Client A Private Data | JSON/JSONL/CSV parser (matter-a only) | Evidence / Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/matters/matter-a/data/claim_predictions.csv` | 2,405 | Client A Private Data | JSON/JSONL/CSV parser (matter-a only) | Evidence / Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/matters/matter-a/data/claim_predictions.jsonl` | 5,933 | Client A Private Data | JSON/JSONL/CSV parser (matter-a only) | Evidence / Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/matters/matter-a/data/current_payment_status.json` | 462 | Client A Private Data | JSON/JSONL/CSV parser (matter-a only) | Evidence / Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/matters/matter-a/data/entity_mentions.jsonl` | 8,472 | Client A Private Data | JSON/JSONL/CSV parser (matter-a only) | Evidence / Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/matters/matter-a/data/evidence_registry.jsonl` | 133,968 | Client A Private Data | JSON/JSONL/CSV parser (matter-a only) | Evidence / Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/matters/matter-a/data/invoice_switch_test.json` | 2,295 | Client A Private Data | JSON/JSONL/CSV parser (matter-a only) | Evidence / Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/matters/matter-a/data/payment_comparison_by_version.csv` | 4,236 | Client A Private Data | JSON/JSONL/CSV parser (matter-a only) | Evidence / Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/matters/matter-a/data/payment_facts_by_version.json` | 6,060 | Client A Private Data | JSON/JSONL/CSV parser (matter-a only) | Evidence / Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/matters/matter-a/data/petition_query_Q10.jsonl` | 311 | Client A Private Data | JSON/JSONL/CSV parser (matter-a only) | Evidence / Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/matters/matter-a/data/private_sources.jsonl` | 5,128 | Client A Private Data | JSON/JSONL/CSV parser (matter-a only) | Evidence / Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/matters/matter-a/data/processed_pdf_pages.jsonl` | 5,128 | Client A Private Data | JSON/JSONL/CSV parser (matter-a only) | Evidence / Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/matters/matter-a/data/research_Q10.json` | 35,412 | Client A Private Data | JSON/JSONL/CSV parser (matter-a only) | Evidence / Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/matters/matter-a/data/workspace_manifest.json` | 439 | Client A Private Data | JSON/JSONL/CSV parser (matter-a only) | Evidence / Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/matters/matter-a/indexes/private_searchable_evidence.jsonl` | 49,392 | Client A Private Data | JSON/JSONL/CSV parser (matter-a only) | Evidence / Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/matters/matter-a/meetings/client_a_meeting.txt` | 4,025 | Client A Meeting Data | CSV/JSON/TXT parser (matter-a only) | Meeting Intelligence | Verified |
| `VAIDH_APP_DATA/matters/matter-a/meetings/predicted_roles.csv` | 56,655 | Client A Meeting Data | CSV/JSON/TXT parser (matter-a only) | Meeting Intelligence | Verified |
| `VAIDH_APP_DATA/matters/matter-a/minutes/structured_minutes.json` | 47,651 | Client A Meeting Data | CSV/JSON/TXT parser (matter-a only) | Meeting Intelligence | Verified |
| `VAIDH_APP_DATA/matters/matter-a/source_pdfs/petition.pdf` | 278,601 | Original Source PDF | Binary HTTP streaming with matter RBAC | Document Intelligence | Verified |
| `VAIDH_APP_DATA/matters/matter-a/source_pdfs/response_v1.pdf` | 278,517 | Original Source PDF | Binary HTTP streaming with matter RBAC | Document Intelligence | Verified |
| `VAIDH_APP_DATA/matters/matter-a/source_pdfs/response_v2.pdf` | 278,579 | Original Source PDF | Binary HTTP streaming with matter RBAC | Document Intelligence | Verified |
| `VAIDH_APP_DATA/matters/matter-b/data/entity_mentions.jsonl` | 5,417 | Client B Private Data | JSON/JSONL parser (matter-b only) | Document Intelligence / Sources | Verified |
| `VAIDH_APP_DATA/matters/matter-b/data/evidence_registry.jsonl` | 13,775 | Client B Private Data | JSON/JSONL parser (matter-b only) | Document Intelligence / Sources | Verified |
| `VAIDH_APP_DATA/matters/matter-b/data/invoice_switch_test.json` | 1,571 | Client B Private Data | JSON/JSONL parser (matter-b only) | Document Intelligence / Sources | Verified |
| `VAIDH_APP_DATA/matters/matter-b/data/private_sources.jsonl` | 2,551 | Client B Private Data | JSON/JSONL parser (matter-b only) | Document Intelligence / Sources | Verified |
| `VAIDH_APP_DATA/matters/matter-b/data/processed_pdf_pages.jsonl` | 2,551 | Client B Private Data | JSON/JSONL parser (matter-b only) | Document Intelligence / Sources | Verified |
| `VAIDH_APP_DATA/matters/matter-b/data/workspace_manifest.json` | 232 | Client B Private Data | JSON/JSONL parser (matter-b only) | Document Intelligence / Sources | Verified |
| `VAIDH_APP_DATA/matters/matter-b/indexes/private_searchable_evidence.jsonl` | 3,485 | Client B Private Data | JSON/JSONL parser (matter-b only) | Document Intelligence / Sources | Verified |
| `VAIDH_APP_DATA/matters/matter-b/source_pdfs/private_note.pdf` | 278,348 | Original Source PDF | Binary HTTP streaming with matter RBAC | Document Intelligence | Verified |
| `VAIDH_APP_DATA/matters/matter-b/source_pdfs/response.pdf` | 278,272 | Original Source PDF | Binary HTTP streaming with matter RBAC | Document Intelligence | Verified |
| `VAIDH_APP_DATA/models/dense_e5/config.json` | 742 | Dense E5 Embedding Model | AutoModel / safetensors | Legal Research (Dense) | Verified |
| `VAIDH_APP_DATA/models/dense_e5/model.safetensors` | 1,112,197,096 | Dense E5 Embedding Model | AutoModel / safetensors | Legal Research (Dense) | Verified |
| `VAIDH_APP_DATA/models/dense_e5/tokenizer.json` | 17,082,987 | Dense E5 Embedding Model | AutoModel / safetensors | Legal Research (Dense) | Verified |
| `VAIDH_APP_DATA/models/dense_e5/tokenizer_config.json` | 383 | Dense E5 Embedding Model | AutoModel / safetensors | Legal Research (Dense) | Verified |
| `VAIDH_APP_DATA/models/meeting_classifier/config.json` | 1,335 | Meeting 12-Role Classifier | MiniLM-L12 / safetensors | Meeting Intelligence | Verified |
| `VAIDH_APP_DATA/models/meeting_classifier/model.safetensors` | 133,481,776 | Meeting 12-Role Classifier | MiniLM-L12 / safetensors | Meeting Intelligence | Verified |
| `VAIDH_APP_DATA/models/meeting_classifier/tokenizer.json` | 711,661 | Meeting 12-Role Classifier | MiniLM-L12 / safetensors | Meeting Intelligence | Verified |
| `VAIDH_APP_DATA/models/meeting_classifier/tokenizer_config.json` | 379 | Meeting 12-Role Classifier | MiniLM-L12 / safetensors | Meeting Intelligence | Verified |
| `VAIDH_APP_DATA/models/selected_reranker/config.json` | 895 | Selected Reranker (A_all_negatives) | Cross-encoder / safetensors | Legal Research (Rerank) | Verified |
| `VAIDH_APP_DATA/models/selected_reranker/model.safetensors` | 470,588,492 | Selected Reranker (A_all_negatives) | Cross-encoder / safetensors | Legal Research (Rerank) | Verified |
| `VAIDH_APP_DATA/models/selected_reranker/tokenizer.json` | 17,082,987 | Selected Reranker (A_all_negatives) | Cross-encoder / safetensors | Legal Research (Rerank) | Verified |
| `VAIDH_APP_DATA/models/selected_reranker/tokenizer_config.json` | 343 | Selected Reranker (A_all_negatives) | Cross-encoder / safetensors | Legal Research (Rerank) | Verified |
| `VAIDH_APP_DATA/provenance/export_counts.json` | 640 | Package Metadata / Contract | JSON/MD parser | Core Contract | Verified |
| `VAIDH_APP_DATA/reports/acceptance_matrix.json` | 2,516 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `VAIDH_APP_DATA/reports/cache_benchmark.json` | 1,128 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `VAIDH_APP_DATA/reports/client_isolation_report.json` | 488 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `VAIDH_APP_DATA/reports/export_privacy_audit.json` | 314 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `VAIDH_APP_DATA/reports/failure_diagnostic.json` | 616 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `VAIDH_APP_DATA/reports/meeting_classifier_report.json` | 2,409 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `VAIDH_APP_DATA/reports/meeting_finetuned_per_class.csv` | 773 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `VAIDH_APP_DATA/reports/meeting_model_comparison.csv` | 228 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `VAIDH_APP_DATA/reports/public_reranker_per_query.csv` | 4,269 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `VAIDH_APP_DATA/reports/release_gate.json` | 1,189 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `VAIDH_APP_DATA/reports/retrieval_per_query.csv` | 11,501 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `VAIDH_APP_DATA/reports/task11_regression_report.json` | 23,732 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `VAIDH_APP_DATA/reports/task9_task10_integration_report.json` | 2,707 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `VAIDH_APP_DATA/reports/technical_report.md` | 2,573 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `VAIDH_APP_DATA/schemas/citation.schema.json` | 813 | JSON Data Contract Schema | JSON Schema | Core Contract | Verified |
| `VAIDH_APP_DATA/schemas/evidence_record.schema.json` | 1,206 | JSON Data Contract Schema | JSON Schema | Core Contract | Verified |
| `VAIDH_APP_DATA/schemas/research_result.schema.json` | 834 | JSON Data Contract Schema | JSON Schema | Core Contract | Verified |
| `VAIDH_APP_DATA/shared_public/data/corpus_documents.jsonl` | 6,146,084 | Shared Public Corpus / Metadata | JSON/JSONL parser | Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/shared_public/data/entity_mentions.jsonl` | 7,314 | Shared Public Corpus / Metadata | JSON/JSONL parser | Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/shared_public/data/evidence_registry.jsonl` | 18,773,449 | Shared Public Corpus / Metadata | JSON/JSONL parser | Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/shared_public/data/graph_path_audit.json` | 326 | Shared Public Corpus / Metadata | JSON/JSONL parser | Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/shared_public/data/graph_summary.json` | 170 | Shared Public Corpus / Metadata | JSON/JSONL parser | Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/shared_public/data/hindi_contract_act_page2_native.txt` | 6,464 | Shared Public Corpus / Metadata | JSON/JSONL parser | Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/shared_public/data/hindi_contract_act_page2_ocr_candidate.txt` | 7,168 | Shared Public Corpus / Metadata | JSON/JSONL parser | Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/shared_public/data/hindi_contract_act_page2_review.json` | 1,063 | Shared Public Corpus / Metadata | JSON/JSONL parser | Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/shared_public/data/passages.jsonl` | 16,968,021 | Shared Public Corpus / Metadata | JSON/JSONL parser | Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/shared_public/data/processed_pdf_pages.jsonl` | 20,318 | Shared Public Corpus / Metadata | JSON/JSONL parser | Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/shared_public/data/public_queries.jsonl` | 2,423 | Shared Public Corpus / Metadata | JSON/JSONL parser | Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/shared_public/data/public_query_results.jsonl` | 6,356,459 | Shared Public Corpus / Metadata | JSON/JSONL parser | Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/shared_public/data/reranker_public_summary.json` | 420 | Shared Public Corpus / Metadata | JSON/JSONL parser | Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/shared_public/data/research_Q09.json` | 41,427 | Shared Public Corpus / Metadata | JSON/JSONL parser | Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/shared_public/data/retrieval_summary.json` | 271 | Shared Public Corpus / Metadata | JSON/JSONL parser | Docs / Research / Sources | Verified |
| `VAIDH_APP_DATA/shared_public/graph/graph_edges.jsonl` | 69,852 | Knowledge Graph | JSON/JSONL nodes & evidence-backed edges | Legal Research (Graph) | Verified |
| `VAIDH_APP_DATA/shared_public/graph/graph_nodes.json` | 4,774 | Knowledge Graph | JSON/JSONL nodes & evidence-backed edges | Legal Research (Graph) | Verified |
| `VAIDH_APP_DATA/shared_public/graph/vaidh_legal_graph.pkl` | 56,004 | Knowledge Graph | JSON/JSONL nodes & evidence-backed edges | Legal Research (Graph) | Verified |
| `VAIDH_APP_DATA/shared_public/indexes/bm25_index.pkl` | 7,078,048 | BM25 Index / Tokens | Pure-Python BM25 over bm25_tokens.jsonl (or rank_bm25 pkl) | Legal Research (Sparse) | Verified |
| `VAIDH_APP_DATA/shared_public/indexes/bm25_tokens.jsonl` | 9,985,400 | BM25 Index / Tokens | Pure-Python BM25 over bm25_tokens.jsonl (or rank_bm25 pkl) | Legal Research (Sparse) | Verified |
| `VAIDH_APP_DATA/shared_public/indexes/dense_embeddings.npy` | 28,880,000 | Dense Vector Index | NumPy embeddings + ordered passage IDs | Legal Research (Dense) | Verified |
| `VAIDH_APP_DATA/shared_public/indexes/dense_index_config.json` | 868 | Dense Vector Index | NumPy embeddings + ordered passage IDs | Legal Research (Dense) | Verified |
| `VAIDH_APP_DATA/shared_public/indexes/dense_passage_ids.json` | 310,458 | Dense Vector Index | NumPy embeddings + ordered passage IDs | Legal Research (Dense) | Verified |
| `VAIDH_APP_DATA/shared_public/indexes/passages.jsonl` | 16,968,021 | Package Metadata / Contract | JSON/MD parser | Core Contract | Verified |
| `VAIDH_APP_DATA/shared_public/source_pdfs/controlled_ocr_en_scan.pdf` | 55,378 | Original Source PDF | Binary HTTP streaming with matter RBAC | Document Intelligence | Verified |
| `VAIDH_APP_DATA/shared_public/source_pdfs/controlled_ocr_hi_scan.pdf` | 54,927 | Original Source PDF | Binary HTTP streaming with matter RBAC | Document Intelligence | Verified |
| `VAIDH_APP_DATA/shared_public/source_pdfs/statute-contract_source_en.pdf` | 712,769 | Original Source PDF | Binary HTTP streaming with matter RBAC | Document Intelligence | Verified |
| `VAIDH_APP_DATA/shared_public/source_pdfs/statute_contract_source_hi.pdf` | 1,844,543 | Original Source PDF | Binary HTTP streaming with matter RBAC | Document Intelligence | Verified |
| `VAIDH_APP_DATA/training/checked_reranker_pairs.csv` | 121,814 | Training / Validation / Audit Log | JSON/CSV parser | Evaluation / Docs | Verified |
| `VAIDH_APP_DATA/training/duplicate_report.json` | 438 | Training / Validation / Audit Log | JSON/CSV parser | Evaluation / Docs | Verified |
| `VAIDH_APP_DATA/training/final_training_log.csv` | 123 | Training / Validation / Audit Log | JSON/CSV parser | Evaluation / Docs | Verified |
| `VAIDH_APP_DATA/training/ocr_cer_report.json` | 1,358 | Training / Validation / Audit Log | JSON/CSV parser | Evaluation / Docs | Verified |
| `VAIDH_APP_DATA/training/reranker_checkpoint_manifest.json` | 864 | Training / Validation / Audit Log | JSON/CSV parser | Evaluation / Docs | Verified |
| `VAIDH_APP_DATA/training/reranker_final_report.json` | 3,652 | Training / Validation / Audit Log | JSON/CSV parser | Evaluation / Docs | Verified |
| `VAIDH_APP_DATA/training/reranker_pair_validation_report.json` | 861 | Training / Validation / Audit Log | JSON/CSV parser | Evaluation / Docs | Verified |
| `VAIDH_APP_DATA/training/reranker_validation_model_selection.csv` | 106 | Training / Validation / Audit Log | JSON/CSV parser | Evaluation / Docs | Verified |
| `VAIDH_APP_DATA/training/validation_configuration_comparison.csv` | 103 | Training / Validation / Audit Log | JSON/CSV parser | Evaluation / Docs | Verified |
| `VAIDH_APP_DATA/training/validation_epoch_log.csv` | 366 | Training / Validation / Audit Log | JSON/CSV parser | Evaluation / Docs | Verified |
| `task10_legal_orchestration/predictions/research_2dd10d3641417594.json` | 35,412 | Task 10 Orchestration Outputs | JSON parser | Research / Audit | Verified |
| `task10_legal_orchestration/predictions/research_ddc1ab2ef2299d94.json` | 41,427 | Task 10 Orchestration Outputs | JSON parser | Research / Audit | Verified |
| `task10_legal_orchestration/reports/task9_task10_final_integration_report.json` | 2,707 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `task11_regression_audit/reports/corrected_petition_payment_facts.json` | 7,970 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `task11_regression_audit/reports/graph_path_source_audit.json` | 326 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `task11_regression_audit/reports/petition_date_correction_audit.json` | 960 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `task11_regression_audit/reports/release_gate.json` | 1,189 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `task11_regression_audit/reports/task11_full_regression_report.json` | 23,732 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `task11_regression_audit/reports/vaidh_12_task_acceptance_matrix.csv` | 1,596 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `task11_regression_audit/reviews/hindi_contract_act_page2_native.txt` | 6,464 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `task11_regression_audit/reviews/hindi_contract_act_page2_ocr_candidate.txt` | 7,168 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `task11_regression_audit/reviews/hindi_contract_act_page2_review.json` | 1,063 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `task9_evidence_registry/registry/unified_evidence_registry.jsonl` | 18,921,192 | Task 9 Audit Registry (non-exposed) | Audit-only reference (never exposed combined) | Audit / Verification | Verified |
| `task9_evidence_registry/reports/registry_manifest.json` | 1,598 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `task9_evidence_registry/reports/resolver_and_access_audit.json` | 593 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `verification_reports/acceptance_matrix.json` | 2,516 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `verification_reports/release_gate.json` | 1,189 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `verification_reports/task11_full_regression_report.json` | 23,732 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `verification_reports/task11_regression_report.json` | 23,732 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `verification_reports/vaidh_12_task_acceptance_matrix.csv` | 1,596 | Evaluation / Regression Report | JSON/CSV/MD parser | Evaluation & Dependability | Verified |
| `PACKAGE_CONTENTS.json` | 42,804 | Package Metadata / Contract | JSON/MD parser | Core Contract | Root metadata |
| `PACKAGE_VALIDATION.json` | 431 | Package Metadata / Contract | JSON/MD parser | Core Contract | Root metadata |
| `PACKAGE_README.md` | 740 | Package Metadata / Contract | JSON/MD parser | Core Contract | Root metadata |
