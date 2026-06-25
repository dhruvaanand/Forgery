# Handwriting Profile Review

Open the PNG sheets in this folder and find bad crops.
To reject a glyph, add its `field_id` to `profiles/default/rejects.json`.
The renderer skips rejected glyphs automatically.

Example:

```json
{ "rejected_field_ids": ["p1_lowercase_022"] }
```
