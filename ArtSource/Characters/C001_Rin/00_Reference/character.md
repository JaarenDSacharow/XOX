# C001 Rin Kawamura

Main character (VN protagonist). Pilot character for the art-to-rig pipeline.

## Vitals (director-supplied, 2026-12-10)
| Field | Value |
|---|---|
| Character ID | C001 |
| Age | 22 |
| Birthplace | Tokyo, Japan |
| Height | **165 cm** (5'5") |
| Weight | 50 kg (112 lb) |
| Weight class (reference) | Strawweight (≤ 52.2 kg) |
| Arm span | **165 cm (1.0× height)**: director override, package v3. The sheets draw ~148 cm (0.89×); model to 165 cm |

## Fighting-style metadata
| Field | Value |
|---|---|
| Style / discipline | MMA (all-round) |
| Stance | **Orthodox** (left foot forward, right hand power) |
| Build notes | Lean, athletic striker's build, with visible abdominal definition, defined calves and quads, and narrow shoulders. |

## Variants
| Variant ID | Use | Pieces | Notes |
|---|---|---|---|
| `Fight` | Bouts | Sports top, fight shorts, fingerless MMA gloves, open-toe/open-heel ankle wraps, choker | Tight-fitting: no secondary motion needed except hair |
| `Street` | VN scenes **and story fights outside the octagon** (fight-capable) | Open pink zip hoodie (with hood and drawstrings), the same sports top, grey baggy cargo pants, white low-top sneakers, fingerless gloves (intentional), choker | Hood, hem, drawstrings and pockets get physics bones, not cloth simulation (design D9/D11). Must pass ROM and combat tests |

Damage states (director, 2026-12-10): **bruising, cuts, redness**, rendered as cel-style material masks (design D10).

Shading: **anime/cel** (design D10). The hex values below are the lit tones (Base Color); the shadow tones become Shade Color.

## Color / material callouts (confirmed by the director, 2026-12-10)
| Element | Hex (lit tone) | Material | Notes |
|---|---|---|---|
| Skin (base, lit) | `#E8B79D` | Skin (cel) | Shadow tone on sheet ≈ `#D79D84` |
| Hair | `#8B6554` (mid) / `#6C4B3B` (shadow) | Hair cards | Chestnut brown, short bob, side-swept bangs over her right eye |
| Eyes (iris) | `#74493A` | Eye | Warm brown |
| Sports top | `#3B3639` | Stretch synthetic, matte | Near-black. Pink diagonal stripe `#F05F98` |
| Fight shorts | `#3D393A` | Stretch synthetic | Pink side panels `#E9578F`, white slash accents `#FBFAFA` |
| MMA gloves | `#3B373B` | Leather/synthetic, slight sheen | Fingerless. The light patch on the back of the hand is a **cutout** showing skin |
| Ankle wraps | `#38353A` | Elastic fabric | Open toe, open heel |
| Choker | `#403530` | Fabric/leather | Worn in both outfits |
| Hoodie | `#E890A1` | Cotton fleece | Lining darker pink ≈ `#A15666` |
| Cargo pants | `#6D6C71` | Cotton twill | Seams/shadow ≈ `#545257` |
| Sneakers | `#ECE8E5` | Leather/canvas | White low-top |
