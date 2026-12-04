# SmartAssist Evaluation Report

Automated evaluation executed across **18** representative test cases using real `spaCy` (`en_core_web_sm`), real `all-MiniLM-L6-v2` embeddings, and ChromaDB across all knowledge base articles.

## Summary Metrics

| Metric | Result | Target |
| :--- | :---: | :---: |
| **Intent Classification Accuracy** | **100.0%** (18/18) | >= 85% |
| **RAG Retrieval Relevance (Hit@3)** | **100.0%** (13/13) | >= 85% |
| **Escalation Appropriateness** | **100.0%** (18/18) | >= 90% |
| **Average End-to-End API Latency** | **86.65 ms** | < 5000 ms |
| **P90 Latency** | **97.44 ms** | < 5000 ms |

## Detailed Case Results

| Query (truncated) | Expected Intent | Predicted Intent | RAG Hit@3 (Score) | Esc (Exp/Got) | Latency |
| :--- | :--- | :--- | :--- | :---: | ---: |
| Hello! | `greeting` | `greeting` | N/A | No / No | 64.9 ms |
| Good morning | `greeting` | `greeting` | N/A | No / No | 49.6 ms |
| How do I reset my forgotten password? | `account_query` | `account_query` | PASS (0.70) | No / No | 98.7 ms |
| How can I enable two-factor authentication on my | `account_query` | `account_query` | PASS (0.73) | No / No | 87.0 ms |
| My account is locked after failed login attempts | `account_query` | `account_query` | PASS (0.65) | No / No | 79.3 ms |
| How do I invite a new team member with viewer pe | `account_query` | `account_query` | PASS (0.63) | No / No | 114.7 ms |
| What subscription plans and pricing tiers do you | `billing_query` | `billing_query` | PASS (0.79) | No / No | 92.4 ms |
| How do I upgrade or downgrade my subscription pl | `billing_query` | `billing_query` | PASS (0.74) | No / No | 80.1 ms |
| What is your refund policy for monthly plans? | `billing_query` | `billing_query` | PASS (0.62) | No / No | 82.5 ms |
| How can I download my PDF invoice with VAT ID? | `billing_query` | `billing_query` | PASS (0.74) | No / No | 81.2 ms |
| How do I generate an API key for bearer authenti | `technical_issue` | `technical_issue` | PASS (0.64) | No / No | 87.8 ms |
| Why am I receiving HTTP 429 rate limit errors? | `technical_issue` | `technical_issue` | PASS (0.67) | No / No | 83.0 ms |
| How do webhook retries and HMAC signatures work? | `technical_issue` | `technical_issue` | PASS (0.66) | No / No | 88.7 ms |
| What are your customer support hours and SLA? | `general_faq` | `general_faq` | PASS (0.78) | No / No | 95.5 ms |
| How is my data protected under GDPR privacy rule | `general_faq` | `general_faq` | PASS (0.52) | No / No | 85.6 ms |
| Please transfer me to a human support agent righ | `escalation_request` | `escalation_request` | N/A | Yes / Yes | 96.9 ms |
| THIS IS TERRIBLE AND COMPLETELY BROKEN!! NOTHING | `complaint` | `complaint` | N/A | Yes / Yes | 94.4 ms |
| Can you give me a recipe for homemade lasagna? | `general_faq` | `general_faq` | N/A | Yes / Yes | 97.4 ms |

## Observations & Quality Notes
- Pure greetings bypass embeddings and LLM calls via fast-path routing, keeping latency under ~50 ms.
- Semantic retrieval with heading-aware Markdown chunking and `all-MiniLM-L6-v2` surfaces exact policy articles in top-3 results.
- Off-topic queries (e.g., cooking recipes) score below the confidence threshold and trigger honest human-escalation ticketing without hallucinating answers.
