# StoryWeaver Project Summary

This document is a concise explanation of the final integrated system for teammates working on the report and presentation.

## 1. Project Goal

Our project aims to build an AI-powered text adventure game that:

- accepts player actions
- identifies player intent
- generates the next part of the story dynamically
- keeps the plot reasonably consistent across multiple turns
- supports interactive gameplay through a user-friendly interface

In our final system, we implemented a **unified Gradio-based game interface** that integrates two different algorithm versions developed by teammates.

## 2. Final System Structure

The final project contains three runnable backends inside one unified interface.

### Version 1: Algorithm A

`Algorithm A` is a modular fantasy text-adventure system.

Main characteristics:

- cloud-based language model calls
- intent recognition
- state tracking
- lightweight consistency checking
- dynamic narrative generation

Strengths:

- better story quality
- stronger narrative feel
- more aligned with the original project goal of dynamic plot generation

Weaknesses:

- slower response time
- cloud dependency
- option generation can still be unstable in some turns

Best use:

- main demonstration backend
- report discussion for dynamic generation

### Version 2: Algorithm B

`Algorithm B` originated as an FF7-themed narrative system.

In the final integrated system, we keep its **original full pipeline** as the default path in the unified app, while preserving a lightweight local fallback only when full startup fails:

- FF7-themed role selection
- multi-turn interactive flow
- original heavy local pipeline for comparison
- lightweight fallback mode for safety

Strengths:

- preserves the teammate's original FF7-oriented system
- useful for backend comparison
- provides a second runnable narrative path in the unified app

Weaknesses:

- slower and less stable than Algorithm A in live use
- narrative quality is inconsistent across runs
- free-text actions are less reliable than Algorithm A

Best use:

- comparison / backup demo
- report discussion for tradeoffs between different backend designs

### Version 3: Offline Demo Backend

This is a simple fallback mode.

Purpose:

- guarantees the app can still run even without model downloads or API access
- ensures demo safety

It is not our main algorithm contribution, but it is useful for system robustness.

## 3. Unified System Development Contribution

The system development work focused on **integration and deployment**, not only isolated algorithms.

Main system-level contributions:

- integrated multiple algorithm versions into one web interface
- built a unified Gradio app
- added backend switching
- added role selection and state display
- added environment-based API configuration
- added fallback logic for unstable generations
- added safe demo modes for presentation

This system development work is important because it turns separate NLP components into a usable interactive application.

## 4. System Workflow

The user-facing workflow is:

1. user launches the unified app
2. user selects a backend
3. user optionally selects a role
4. user enters free text or clicks an action button
5. backend processes the input
6. story state is updated
7. next story segment is shown
8. new actions are generated for the next turn

## 5. How The Two Main Versions Differ

### Algorithm A

- generation-focused
- stronger story writing
- slower
- better for showcasing AI narrative capability

### Algorithm B

- FF7 pipeline-focused
- useful for backend comparison
- weaker narrative consistency than Algorithm A
- better as a secondary demo than the main showcase

## 6. Suggested Presentation Positioning

To present the system clearly:

- describe the project as a **multi-backend interactive narrative system**
- explain that we explored different tradeoffs between:
  - narrative quality
  - response speed
  - system stability

Suggested wording:

> We implemented a unified StoryWeaver system that integrates two algorithmic versions.  
> Algorithm A focuses more on story generation quality and dynamic narrative continuity, while Algorithm B preserves an FF7-oriented original pipeline for comparison and backup demonstration.  
> This allowed us to compare different practical tradeoffs in real-time NLP game systems.

## 7. Honest Limitations

These limitations should be stated clearly in the report and presentation.

- narrative consistency is not perfect across all turns
- Algorithm A is slower and depends on cloud APIs
- Algorithm B remains less coherent and less reliable than Algorithm A during live interaction
- some fallback turns may still feel template-based

This is not a weakness in presentation if explained honestly. It shows you understand the tradeoffs and engineering constraints.

## 8. Final Evaluation For Submission

The current project version is:

- runnable
- demonstrable
- suitable for report writing
- suitable for class presentation

It is not a perfect production-grade story generation system, but it is a valid NLP course project prototype that demonstrates:

- NLP-driven interaction
- multi-turn story generation
- intent-aware action flow
- system integration
- practical engineering tradeoffs

## 9. Recommended Demo Plan

Use this order during the presentation:

1. briefly introduce the project goal
2. explain the unified system architecture
3. show Algorithm A as the main narrative demo
4. show Algorithm B as the comparison / backup demo
5. conclude with strengths, limitations, and future improvements
