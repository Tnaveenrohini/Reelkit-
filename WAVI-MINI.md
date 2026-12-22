# Wavi Mini v1

This is a constrained, WaveRise-owned support intent model, **not a general-purpose
generative language model**. It recognises seven workflows using a TF-IDF character
and word feature classifier with supervised class/language centroids. There is
also a negative class, and a minimum score plus margin requirement for abstention.

- 160 authored training phrases across English, Roman Telugu and Telugu.
- About 5,001 sparse learned weights, trained deterministically in Python on
  import; no model download, external AI service, new dependency, API key or GPU.
- Seven reviewed answer templates per supported language group, with fixed
  WaveRise links. Predictions do not execute actions or produce arbitrary text.
- No training on or persistence of visitor messages. Existing support handling,
  account/admin access and opt-in cloud AI consent remain separate.
- Ambiguous, short, sensitive, unsupported-language and troubleshooting questions
  continue to the existing Wavi engine. A score is a similarity measure, not a
  probability; the tiny evaluation is not evidence of general language ability.

## Test and rollback

Run `python -m pytest -q tests/test_mini_ai.py tests/test_bot.py tests/test_bot_protection.py`.
The holdout tests are hand-authored and separate from the training data.
Integrated tests exercise the existing `POST /api/help` endpoint, no cloud
consent, the localized answer and rollback. The live site is not changed by
this review branch. To turn the model off on a deployment, set
`WAVI_MINI_ENABLED=0` and redeploy; the previous help engine remains intact.
Training data changes should be reviewed and tested before release. Don't enable
full AI music generation based on this model.
