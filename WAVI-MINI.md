# Wavi Mini v2

This is a constrained, WaveRise-owned support intent model, **not a general-purpose
generative language model**. It recognises seven workflows using a TF-IDF character
and word feature classifier with supervised class/language centroids. There is
also a negative class, and a minimum score plus margin requirement for abstention.

- 364 authored training phrases across English, Telugu, Hindi and Tamil, including Romanized forms.
- About 11,261 sparse learned weights, trained deterministically in Python on
  import; no model download, external AI service, new dependency, API key or GPU.
- Seven reviewed answer templates for each of seven writing styles, with fixed
  WaveRise links. Predictions do not execute actions or produce arbitrary text.
- No training on or persistence of visitor messages. Existing support handling,
  account/admin access and opt-in cloud AI consent remain separate.
- Low-coverage, short, sensitive, unsupported-language and troubleshooting queries
  continue to the existing Wavi engine. If two supported workflows match strongly
  with similar scores, the model asks which one to prioritize. A score is a similarity measure, not a
  probability; the tiny evaluation is not evidence of general language ability.

## Test and rollback

Run `python -m pytest -q tests/test_mini_ai.py tests/test_bot.py tests/test_bot_protection.py`.
The holdout tests are hand-authored and separate from the training data.
The evaluation includes 49 held-out queries; integrated tests exercise the existing `POST /api/help` endpoint, no cloud
consent, the localized answer and rollback. The live site is not changed by
this review branch. To turn the model off on a deployment, set
`WAVI_MINI_ENABLED=0` and redeploy; the previous help engine remains intact.
Training data changes should be reviewed and tested before release. Don't enable
full AI music generation based on this model.
