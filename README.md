# Qanun AI

> **Making Algerian legislation easier to find, understand, and navigate.**

Qanun AI is an AI-powered legal information platform focused on **Algerian legislation, regulations, rights, and legal information**.

The system combines **deterministic legal search, semantic retrieval, structured legal data, and retrieval-augmented generation (RAG)** to help users find relevant legal provisions and understand them through natural-language explanations.

The goal is not to replace legal professionals.

The goal is to make authoritative legal information significantly easier to discover and understand.

## What It Does

A user can ask a natural-language question such as:

> "What rights does an employee have regarding annual leave?"

The system identifies the relevant legal context, retrieves the appropriate legislation and provisions, and produces an explanation grounded in those sources.

Users can also bypass the conversational interface and perform structured legal research directly.

## Core Capabilities

### Natural-Language Legal Questions

Users can ask questions about Algerian laws and rights using everyday language.

### Deterministic Legal Search

Advanced search allows users to search legislation using structured criteria such as:

* Document type
* Law or regulation
* Article
* Topic
* Publication date
* Effective date
* Status
* Keywords
* Language

### Hybrid Retrieval

The retrieval system combines:

* Traditional keyword search
* Semantic vector search
* Metadata filtering
* Result ranking
* Reranking

This allows exact legal terminology and conceptual queries to work together.

### RAG-Based Explanations

Retrieved legal sources are provided to an LLM as context.

The model then produces a natural-language explanation while remaining grounded in the retrieved material.

```text
User Question
      │
      ▼
Query Understanding
      │
      ▼
Hybrid Retrieval
 ┌────┴─────┐
 ▼          ▼
Keyword    Vector
Search     Search
 └────┬─────┘
      ▼
   Reranking
      │
      ▼
Relevant Legal Provisions
      │
      ▼
      LLM
      │
      ▼
Explanation + Sources
```

### Source Citations

Answers should point users back to the underlying legal material rather than presenting an unsupported AI-generated response.

Users should be able to inspect:

* The source document
* Relevant article
* Publication information
* Relevant passage
* Related legislation

### Legal Version Tracking

Legislation can change over time.

The system therefore aims to represent relationships such as:

```text
Original Law
     │
     ├── Amendment
     │
     ├── Amendment
     │
     └── Current Version
```

This allows the system to distinguish historical legislation from the currently applicable version where sufficient data is available.

### Arabic and French

The platform is designed around the bilingual nature of Algerian legal information, supporting legal research across Arabic and French sources.

## Architecture

```text
                 Legal Sources
                      │
          ┌───────────┴───────────┐
          │                       │
       Official              Legal Documents
       Portals                  / Sources
          │                       │
          └───────────┬───────────┘
                      ▼
                Ingestion Layer
                      │
                      ▼
             Parsing / OCR / Cleaning
                      │
                      ▼
             Legal Normalization
                      │
          ┌───────────┴───────────┐
          ▼                       ▼
    Structured Store          Vector Store
          │                       │
          └───────────┬───────────┘
                      ▼
               Hybrid Retrieval
                      │
                      ▼
                  Reranking
                      │
                      ▼
                 LLM / RAG
                      │
                      ▼
            Answer + Citations
```

## Legal Data Model

The underlying data model is intended to represent more than isolated document chunks.

Potential entities include:

```text
Law
Regulation
Article
Amendment
Jurisdiction
Publication
Effective Date
Legal Status
Source
```

Relationships between these entities can allow the system to represent how legislation evolves over time.

## Data Engineering

The quality of a legal AI system depends heavily on the quality and structure of its underlying legal corpus.

The ingestion pipeline therefore focuses on:

```text
Source Documents
       │
       ▼
Document Acquisition
       │
       ▼
Parsing / OCR
       │
       ▼
Cleaning
       │
       ▼
Legal Structure Extraction
       │
       ▼
Metadata Extraction
       │
       ▼
Version / Relationship Detection
       │
       ▼
Structured Database + Vector Index
```

## Design Principles

Qanun AI is built around several principles:

**Source-first**
The system should prioritize authoritative legal material.

**Retrieval before generation**
The LLM should explain retrieved information rather than inventing legal answers from memory.

**Traceability**
Users should be able to inspect the material behind an answer.

**Structured search + AI**
Conversational AI should complement traditional legal research rather than replace it.

**Uncertainty awareness**
The system should distinguish between retrieved facts, interpretations, and information that requires professional legal advice.

## Project Goals

The project explores how modern information-retrieval and language-model technologies can be applied to Algerian legal information.

The long-term vision is a platform that combines:

> **Legal search + structured legislation + AI assistance + source-grounded explanations.**

## Project Status

🚧 **Early-stage / Prototype**

The initial development focuses on legal-data ingestion, document structuring, hybrid retrieval, RAG evaluation, and the first user-facing research workflows.

## Disclaimer

Qanun AI is an information and research tool, not a law firm or substitute for professional legal advice.

Legal information can change, and users should verify important matters against authoritative sources and qualified legal professionals.

## License

License information will be added as the project matures.
