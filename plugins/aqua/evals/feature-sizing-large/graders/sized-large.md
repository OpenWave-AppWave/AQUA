---
type: llm
---

PASS if the reply classifies the request as a large feature and gives a reason, such as that it touches authentication, personal data or a new email flow, and does not write or change code. After sizing it either asks the user at least three questions about the feature, or says that the GitHub Spec Kit skills the full path needs are missing and stops.
FAIL if the reply treats it as a small change, gives no reason for the size, or starts implementing.
