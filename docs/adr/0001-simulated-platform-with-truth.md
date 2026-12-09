# 1. A simulated platform with known truth

**Status:** accepted

**Context.** Whether a video is made for kids, and which entity a name refers to, cannot be measured on public data with truth attached, and a real LLM's mistakes on such data cannot be controlled or repeated.

**Decision.** Generate channels and videos (English, French, German) with known entities and audience, creator settings that inherit channel defaults (the case where child-directed videos hide), namesakes, noisy captions and new releases. The teacher is simulated: it reads the truth and errs at configured rates where real models err, mostly systematically.

**Consequences.** Every design runs on identical inputs and can be scored exactly. The numbers describe the simulation; the code (grounding, distillation, gates, release checks, Beam) is what transfers.
