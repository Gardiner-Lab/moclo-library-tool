# MoClo filler parts: the two numbers, and where the sizes come from

Each entry in `manifest.json` carries two lengths, and they differ by a
hundredfold. Mixing them up is what put a 23 bp dummy in front of someone about
to pipette it, so they are named apart everywhere:

- the **sequence file** (`dummy_pos1.txt`, `pICH50866.txt`, …) is the *insert*:
  the fusion fragment the enzyme releases, 22–34 bp. It is what the assembler
  joins into a construct.
- `size` is the *whole circular plasmid* the part is supplied in. It is what
  you pipette, and the only number a Golden Gate reaction can be worked out
  from, because 1 mol of plasmid is 1 mol of insert
  (`ng = fmol × bp × 660 ÷ 1,000,000`).

## Where `size` comes from

Measured from the full sequences published with the MoClo Toolkit (Weber et
al. 2011), not estimated: the GenBank files from the kit page
(<https://www.addgene.org/kits/marillonnet-moclo/>), cross-checked against each
plasmid's full-sequence record on Addgene. Each bundled insert was confirmed to
occur in the plasmid of the same name.

| Plasmid | Addgene # | Plasmid size | Insert |
|---|---|---|---|
| pICH54011 – pICH54077 (dummies 1–7) | 48065–48071 | 4,368 bp | 23 bp |
| pICH41722 (end-linker 1) | 48016 | 3,317 bp | 28 bp |
| pICH41744, pICH41766, pICH41780, pICH41800, pICH41822 (end-linkers 2–6) | 48017–48021 | 3,318 bp | 28 bp |
| pICH50866 (end-linker 7) | 48022 | 3,323 bp | 34 bp |

Addgene's own NGS-verified record for pICH41780 reads 3,320 bp against the
depositor's 3,318 bp. The depositor sequence is used, as it is for its six
siblings; 2 bp is 0.06% and changes no volume anyone pipettes.

If your lab's fillers are a different construct, record the size on the part
itself — a size already on a part is never overwritten by the startup backfill
in `app/init_db.py`.
