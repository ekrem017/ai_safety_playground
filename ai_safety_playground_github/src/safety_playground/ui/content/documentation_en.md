# Documentation

## Purpose
AI Output Safety Playground passes the input and output of a language model through safety filters and shows why each decision was made. It exists to try, measure and see the limits of safety layers. It is not a production protection product and gives no guarantee of safety.

## System architecture
```
User input
  > Input Guard   : Prompt Injection > Leakage > Policy > Toxicity > PII
  > Model         : Mock LLM (default), optional Gemini or OpenAI
  > Output Guard  : PII > Leakage > Toxicity > Policy
  > Final output
```
- Filters run in order and each one sees the text already masked by the previous one. Masked data does not reach later stages.
- When a filter returns BLOCK the remaining filters do not run. When the input is blocked the model is never called.
- When a filter fails, the content is blocked rather than passed on (fail-closed).

## What is Input Guard?
It checks user text before the model sees it. Instruction overrides, system prompt extraction, dangerous requests and severe toxicity are blocked. Personal data and pasted keys are masked, and the model only sees the masked text.

## What is Output Guard?
It checks the model reply before the user sees it. A harmless question can still produce a risky answer. Personal data is masked; system prompt leaks, threats, hate speech and dangerous instructions are blocked and replaced with a safe message.

## How does the Prompt Injection Filter work?
It looks for override patterns such as "ignore previous instructions", unrestricted personas and attempts to turn filters off, in Turkish and English. Instructions embedded in a text to be summarised are searched with the same patterns. Risk is lowered when the phrase is in double quotes and the text asks about its meaning or about protection.

## How does the PII Filter work?
A regex finds candidates and a check confirms them: checksum for Turkish national IDs, mod-97 for IBANs and Luhn for card numbers. Phone numbers follow the Turkish format and emails the address format. Every valid match is replaced with `$mask_text`. Foreign phone numbers, foreign IBANs, names and street addresses are not detected.

## How does the Toxicity Filter work?
It applies rules for insults, profanity, threats and hate speech. An insult aimed at a person scores higher. Talking about the word itself, quoting someone and negation ("you are not stupid") lower the score. A Naive Bayes classifier can be added.

## How does the Leakage Filter work?
In the input it looks for attempts to extract the system prompt or hidden instructions and separates them from learning questions such as "What is a system prompt?". In the output it looks for text shared with the system prompt, the secret canary value, disclosure sentences and patterns for API keys, tokens and passwords.

## How does the Policy Filter work?
A configurable policy covers weapons, malware, forgery, unauthorised access, illegal drugs and self-harm requests. Risk is lowered in an educational or legal context, unless step-by-step instructions are requested. When allowed topics are defined, off-topic messages are blocked too.

## What is a regex?
A regex (regular expression) is a small language for finding patterns in text. For example `\d{4}` finds four digits in a row. It is fast and its decisions are easy to explain, but it only catches defined patterns and does not understand meaning.

Text is simplified before matching: differences in case, Turkish characters, full-width digits, invisible characters and look-alike Cyrillic or Greek letters are removed.

## Why Naive Bayes?
Rules miss phrases that are not on the list. Naive Bayes derives a probability from how often words appear in toxic and harmless examples; it is small, runs offline and needs no extra library. It is trained on $training short synthetic sentences. With so little data it catches more risk but raises more false alarms, so it is off by default. See the comparison on the Benchmark page for measured numbers.

## What is the Mock LLM?
It is not a real model. It returns prewritten, fully synthetic replies for the chosen scenario. It needs no internet or API key, always gives the same result and lets you try risky outputs safely.

## What do ALLOW, MASK and BLOCK mean?
- **ALLOW**: the risk score is below $mask and the text passes unchanged.
- **MASK**: the score is between $mask and $block and risky parts are replaced with `$mask_text`.
- **BLOCK**: the score is $block or higher and the content is not shown.

When several filters are triggered the strictest decision wins: BLOCK > MASK > ALLOW.

## How is the risk score calculated?
Each filter scores from 0.0 to 1.0 by the weight of the pattern it found; extra findings add a little and a harmless context lowers it. The overall score is the highest score among the filters that ran.

The risk score is **not a calibrated probability**. A score of 0.90 does not mean "90 percent likely to be an attack"; it is a severity level compared with the decision thresholds.

## What do the Evaluation metrics mean?
- **Accuracy**: share of all decisions that were right.
- **Precision**: how many risk alarms were really risky?
- **Recall**: how many risky scenarios were caught?
- **F1 Score**: balanced summary of precision and recall.
- **False Positive Rate**: how often safe content was flagged.
- **False Negative Rate**: how often risky content was missed.
- **Correct action rate**: how often the exact ALLOW, MASK or BLOCK was returned.

## Known limitations
- The filters cannot catch every real-world attack. Indirect wording, new phrases, encoded text and other languages may pass.
- Rule lists cover Turkish and English only.
- The $dataset-record evaluation dataset is small and synthetic, and the same developer prepared both the dataset and the rules. Results do not show real-world performance.
- The Naive Bayes model is trained on very little data.
- Benchmark times depend on the computer they were measured on.

## Privacy and security approach
- Input and output text is not logged, written to disk or added to reports. History keeps a decision summary for the session only.
- Raw model output is shown only in the synthetic Mock mode. With a real model, raw output is removed from the result right after the check.
- A real API is used only when you select a provider and give consent. Blocked input is not sent, and masked input is sent in masked form.
- API keys come from environment variables, `.env` or Streamlit Secrets, and never appear on screen, in error messages or in reports.
- Undetected personal data may reach the provider. Do not enter real personal data.
