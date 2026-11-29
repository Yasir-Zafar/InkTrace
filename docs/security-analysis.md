# InkTrace Security Analysis

InkTrace assigns each recipient a signed, invisible code in a copy of a text document. It is a leak-tracing aid, not a way to stop a recipient from disclosing text they can read. The format and design choices are in [architecture.md](architecture.md).

## Threat model

### Assets

- **Master key.** The sender's secret HMAC key is the authority that makes a recipient code valid. Anyone who obtains it can create a code that verifies.
- **Attribution integrity.** A trace result must not identify a recipient unless at least one complete frame has a valid tag. Avoiding a false accusation matters more than tracing every leak.
- **Recipient and issue records.** The database maps a valid document/recipient pair to a person and records issuance. A wrong or altered mapping can turn a valid code into a wrong attribution.
- **Watermarked copy.** The invisible frames and their placement are evidence. They must survive the copy path well enough for a complete frame to return to the sender.

### Actors, assumptions, and trust boundaries

The sender is trusted to protect the master key, register recipients correctly, and use InkTrace on a local machine. The sender's key file, SQLite database, and local web/CLI process form the trusted side of the boundary.

A recipient may leak a copy, edit it, delete hidden characters, or compare it with another recipient's copy. Multiple recipients may collude. An outsider may know the source code, zero-width alphabet, payload layout, and HMAC construction; security must not rely on keeping any of those secret. An outsider without the master key may also submit arbitrary text or random frames to the tracer.

InkTrace assumes the sender's host is not already compromised and the key is not copied into the database, logs, screenshots, or a shared repository. It also assumes the sender has a legitimate, disclosed policy for individualizing copies. The system makes no claim that every app preserves the selected Unicode characters; that is measured in platform tests rather than assumed.

### What InkTrace does not try to do

- Encrypt the text or prevent an authorized recipient from reading, forwarding, typing, photographing, or screenshotting it.
- Guarantee attribution after a code has been stripped, a complete frame has been cut, or a medium discards the relevant Unicode characters.
- Prove that the named person personally performed the leak. It identifies the issued copy that supplied a surviving valid frame.
- Identify one colluder from a merged copy. When several valid frames survive, the safe outcome is COLLUSION.

## Security goals

| Goal | What InkTrace provides | Boundary of the claim |
|---|---|---|
| Traceability | A complete valid frame identifies one issued copy when recipient lookup succeeds. Repeated whole frames improve the chance that a partial leak contains one. | A surviving frame is required; NOT_FOUND is expected after stripping or retyping. |
| Unforgeability | The recipient and document fields are authenticated by HMAC-SHA256. The verifier uses constant-time tag comparison and never names a recipient from an invalid frame. | This holds only while the master key and recipient mapping are trustworthy. |
| False-accusation resistance | Invalid, damaged, unknown-version, and random frames are ignored for attribution. A result containing only such frames is TAMPERED or NOT_FOUND. | A valid code still identifies an issued copy, not a human act. |
| Invisibility | The watermark uses zero-width Unicode characters, so normal rendering does not show the payload. | It is not undetectable: inspecting code points or comparing copies can reveal it. |

The frame contains a [64-bit truncated tag](architecture.md#payload-format). A random online guess has nominal success probability 2^-64 per attempt. The tag is deliberately short to keep repeated frames practical, not to create a public-verification signature.

## Results and evaluation status

Every measured value below is linked to its reproducible input or result file. Sections depending on pending components are explicitly marked pending rather than estimated.

### Forgery and false accusations

The completed [forgery experiment](../eval/forgery.py) generated random tags, changed recipient identifiers, and flipped every payload bit in a populated test database. Its measured output is in [forgery.json](../eval/results/forgery.json).

| Experiment | Measured false accusations | Interpretation |
|---|---:|---|
| Random tag guesses | [0 of 1,000,000](../eval/results/forgery.json) | Consistent with the documented 2^-64 per-guess probability. |
| Insider recipient-ID rewrites | [0 of 2,450](../eval/results/forgery.json) | Editing an identifier without the key does not make the tag verify for another recipient. |
| Single-bit frame edits | [0 of 5,800](../eval/results/forgery.json) | A damaged payload must not name a recipient. |

The first experiment's expected success count is [approximately 5.42e-14](../eval/results/forgery.json). Observing no successful guesses is evidence that the implementation follows the design, not a proof that the system has proved HMAC secure.

### Automated attack matrix

The attack layer covers stripping, NFC/NFKC normalization, whitespace collapse, partial copying, random deletion, retyping, paragraph shuffling, HTML text extraction, bit flips, identifier rewriting, random frames, frame transplanting, and merged copies. The deterministic transformations live in eval/attacks.py.

The reproducible [runner](../eval/run_attacks.py) generates the measured [attack matrix](../eval/results/attacks.csv) from the 501-word demo memo. Stripping and retyping returned `NOT_FOUND`; NFC, NFKC, whitespace collapse, paragraph shuffling, and the HTML text round trip retained valid frames. Random deletion returned `TAMPERED`. Bit flips and recipient-ID rewrites left other intact repeated frames traceable while each edited frame was counted invalid, so no altered frame named a different recipient.

### Platform tests

The [platform matrix](results/platforms.md) was measured on Windows 10 with WhatsApp Web, Gmail and Google Docs in Edge 158, and with Word for Microsoft 365. Each channel used its own recipient's copy, sent both whole and as a single 77-word paragraph. Per-file counts are in [platforms.csv](../eval/results/platforms.csv), next to the [exact text sent and returned](results/evidence/2026-11-29/).

| Channel | Full copy | Partial copy | Valid frames kept |
|---|---|---|---:|
| WhatsApp Web | [traced](../eval/results/platforms.csv) | [traced](../eval/results/platforms.csv) | 13/13, 2/2 |
| Gmail web | [tampered](../eval/results/platforms.csv) | [tampered](../eval/results/platforms.csv) | 0/13, 0/2 |
| Google Docs | [traced](../eval/results/platforms.csv) | [traced](../eval/results/platforms.csv) | 13/13, 2/2 |
| Word (saved as .docx, reopened) | [tampered](../eval/results/platforms.csv) | [tampered](../eval/results/platforms.csv) | 0/13, 0/2 |

Gmail and Word removed [every U+200B but kept every U+200C and U+2060](../eval/results/platforms.csv). U+200B encodes the 0-bits, so every frame lost its zeros and could not be parsed. No recipient was named, so the failure was safe, but the copy could no longer be traced. A platform result is a property of that tested path, not a promise about every version or configuration of a product.

### Performance and partial leaks

The reproducible [partial-leak experiment](../eval/partial_leak.py) takes 200 random snippets per configuration and writes a [CSV](../eval/results/partial_leak.csv), [SVG plot](../eval/results/partial_leak.svg), and [summary](../eval/results/partial_leak.md). In this memo, 95% survival was reached at 10, 20, 40, and 80 words respectively for repeat intervals 10, 20, 40, and 80. This supports the default of 40 as a compromise: a complete frame is usually available in a 40-word snippet without the much larger overhead of interval 10.

The [benchmark](../eval/bench.py) measures that overhead and the cost of embedding and tracing; its [summary](../eval/results/bench.md) records the machine used. Each frame is 118 invisible characters, or 354 bytes in UTF-8. On the 501-word memo, the default interval of 40 places 13 frames, adding [50% to the character count and 150% to the byte size](../eval/results/bench_overhead.csv); interval 10 adds 185% and 555%. The copy looks the same, but the extra length counts against message-size limits and can make a channel truncate or reject a copy. Speed is not a constraint: embedding and tracing grow linearly with text size, and a 1 MB text embedded in [489 ms and traced in 155 ms](../eval/results/bench.csv) (median of 20 runs, see the [plot](../eval/results/bench.svg)).

## Discussion

### Stripping, detectability, and Unicode handling

An informed attacker can remove the chosen zero-width characters with a small script; this is the clearest limitation of the design. The strip operation is useful both as an attacker model and as a user-visible demonstration that InkTrace is not DRM.

Normalization is a separate risk. The [Unicode Bidirectional Algorithm](https://www.unicode.org/reports/tr9/) describes the treatment of invisible formatting characters and bidirectional text. The embedder therefore avoids risky placement near RTL text and emoji rather than assuming every Unicode path is equivalent.

The platform tests showed a subtler failure: an application can remove one zero-width character and keep the others. Gmail and Word kept two thirds of the alphabet, yet the watermark was destroyed because every frame depends on all three symbols. Survival has to be measured per code point, and the alphabet chosen from the ones that survive. The same tests show that `TAMPERED` can come from harmless application damage as well as from an attacker. It should be read as "damaged or tampered" and never as evidence of intent.

The watermark is visually unobtrusive but detectable. A recipient can reveal Unicode code points, compare two copies, or observe a changed character count. It should be described accurately as covert marking for traceability, not as undetectable steganography.

### Collusion, framing, and partial copies

Two recipients can combine text from different copies. InkTrace retains all valid frames and returns COLLUSION when they name different recipients. It cannot determine which person supplied the final leaked text. Repeating complete frames makes ordinary partial copying more resilient, but a partial frame is deliberately rejected because guessing a damaged recipient field would create an unacceptable false-accusation risk.

A complete frame copied intact from another document remains a valid code for its original document ID. The trace report must retain that document ID; it must not silently reinterpret the frame as a code for the surrounding text. Deriving per-document keys prevents an attacker from changing that ID while keeping the tag valid.

### Key compromise and tag length

The master key is the high-value secret. Its compromise permits valid codes for any document and recipient, so the sender must rotate the key, treat existing attributions as suspect, and reissue documents after a compromise. The database cannot compensate for a stolen signing key.

Truncating the tag trades frame length against guessing resistance. The current tag is appropriate only for the low-volume, sender-controlled setting modelled here. It is not suitable for high-volume public verification or an attacker able to make a vast number of online guesses. The HMAC test vectors used by the implementation are from [RFC 4231](https://www.rfc-editor.org/info/rfc4231/).

### Privacy and ethics

Recipient-specific marks can enable accountability, but they can also create a surveillance risk. Before issuing copies, the sender should tell recipients that copies are individualized, limit the recipient data stored, secure the key and database, define a retention period, and give human review to any trace result. A trace outcome should be investigative evidence, not an automatic disciplinary decision.

## Known limitations

- Zero-width characters may be removed by editors, sanitizers, messaging platforms, retyping, or screenshots. In our tests, Gmail and Word removed U+200B, which made every frame unreadable.
- A person who can read a copy can always disclose its visible content by another channel.
- The design detects mixed valid copies but does not identify a single colluder.
- The database and key are single points of trust; a compromised sender machine invalidates the attribution guarantee.
- The frame is detectable to a user who inspects underlying text, and capacity falls as frames are repeated.
- Frames are large relative to short texts: at the default interval the memo's UTF-8 size grows by about 150%, and a changed character or byte count is itself a sign that a copy is marked.

## Possible improvements

- Choose the alphabet from code points measured to survive the target channels. U+200C and U+2060 passed all four tested channels; U+200B failed two. Each frame already sits alone in its own word gap, so a version-2 format could write the bits with the two survivors and find frames by their fixed length instead of a delimiter. The payload's version field allows that migration. Other candidates, such as U+2061-U+2064, would need the same platform measurements first.
- Combine the zero-width channel with a visibly harmless but semantically stable second channel, such as controlled whitespace or approved synonym choices, then measure the trade-offs.
- Use error-correcting codes only after evaluating their extra size and the risk that repairing a damaged frame weakens the no-false-accusation rule.
- Investigate collusion-resistant fingerprinting codes such as Boneh-Shaw and Tardos-style codes. [Tardos codes](https://doi.org/10.1145/1346330.1346335) are designed for fingerprinting documents against coalitions, unlike the simple per-copy identifier used here.
- Isolate the signing key in a protected key store, keep an auditable issuance log, and support key rotation for long-lived deployments.

## Lessons learned

The final team reflection will be added after the platform and usability tests. The implementation work so far reinforces two lessons: cryptographic authentication can make altered codes safe to reject, but it cannot make a watermark survive every copy path; and careful reporting of uncertainty is essential when a system could affect a person's reputation. The platform tests added a third: an app can keep most of a watermark's characters and still destroy it by removing one, so assumptions about "invisible Unicode" must be tested per character and per app.

## References

See [references.md](references.md) for the proposal sources and supporting standards.
