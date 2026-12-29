# Cake Team Towers dialogue and localization review

**Chapter 3 • Quartz Trials • Premium 4.5.6 • Minecraft Java Edition 26.3**

The Korean pack passes the key, line break, speaker spelling and supporter name checks below. The original map still has three speaker mismatches and three missing chat separators in one function. A fourth separator is missing in Petal Park. The Korean pack supplies that separator through a dedicated translation key. No world file was edited during this review.

## Translation checks

| Check | Result |
| --- | --- |
| Main language | All 54,686 English keys have Korean values in source order. The split and rebuild preserve every value. |
| Protected modules | All 847 entries in `trigger` and `song` match the reviewed files. |
| Additional Korean files | 29 shared menu entries, 8 crafting entries, 106 supplemental entries and 746 entries for world references. Counts include shared keys. |
| Supporters | All 828 matched occurrences across 799 keys retain the source spelling, including case and spaces. |
| Dialogue | 9,077 translated chat messages and 7,663 translated subtitles were checked in the main map namespace. |
| Speaker labels | Each of 243 distinct named labels maps to one Korean spelling. A consistent label alone cannot confirm who spoke in a scene. |

The 26 supplied supporter names include aliases used in the map. Examples include `Dantui People` and `dantui_people`. The check distinguishes the player `U` from a pronoun or part of `UUID`. It also distinguishes the player `Lily` from `Frost Lily` and `Lily Pad`. The roster and aliases are in [build_ko.py](../build_ko.py).

The review distinguished Quartz, Swan and Lazy from ordinary words. It also checked Rose and Vision in character and item contexts. The weapon name in `ctt456.book.3.5` now matches the crafting recipe and item. A joke in `Items_RandomMisc_140_7` retains both Lazy's name and the meaning of the adjective.

### Key alignment and line breaks

The previous working translation lacked `dialog_Spray2`, `dialog_CraftingGuide` and `Reroll Item (Crouch)`. It still contained `Reroll Item (Shift)`. The consolidated file now follows the English pack. The builder joins entries by key and rejects duplicate keys, stale source text and unexpected changes to format tokens.

Three lobby spawn keys ending in `_2`, `_3` and `_4` refer to `ctt_Lobby_Book_34` through `ctt_Lobby_Book_36`. Comparing each Korean page with the referenced English page resolves the apparent line count differences. Three other pages keep the same line counts but place blank lines differently. Check `ctt_Class_Book_26`, `ctt_Token_Shop_Book_1` and `ctt_Token_Shop_Book_3` in the book viewer. The review found no key shift caused by line breaks.

## Original chat commands

All paths below start at `datapacks/CakeTeamPack/data/cake_team_tower/function/floors/`. Line numbers refer to the original archive and start at 1.

### Speaker names and player selectors

In `scenes/dialogue/dialogue.mcfunction`, lines 481–484 display Super, Super, Joey and Super. The selectors and name colors indicate Super, Moose, Super and Moose. Line 481 already matches.

| Line | Displayed name | Player selector | Suggested speaker key |
| --- | --- | --- | --- |
| 482 | Super | `@r[tag=Moose]` | `Floors_Ally00_Universal_16` |
| 483 | Joey | `@r[tag=Super]` | `Floors_Boss08_The_Summoner_45` |
| 484 | Super | `@r[tag=Moose]` | `Floors_Ally00_Universal_16` |

A future map fix can change the speaker component in each command. Editing the shared translations would rename characters in unrelated scenes. Test the `DialogueSuperMooseSong` exchange with two players who have different names.

### Missing closing brackets

| Function and line | Branch | Suggested display fix |
| --- | --- | --- |
| `scenes/dialogue/dialogue.mcfunction` 434 | `DialogueTimmy5` | Insert `{"text":"] "}` after the first selector. Timmy is the addressee. |
| Same function, 500 | `DialogueGroupMeeting` | Close the bracket after Moose's player name, before the component ending in `_364`. |
| Same function, 501 | `DialogueGroupMeeting` | Close the bracket after Thew's player name, before the component ending in `_366`. |
| `shop12_petal_park.mcfunction` 1037 | `S12_DantuiFull` | The Korean value of `shop12_petal_park_6` supplies the missing bracket. Remove that workaround if the source command gains its own bracket. |

Test line 434 with Timmy's `SoulHearts` at or below 50. Only the speaker's name should appear inside the brackets. Check the Petal Park exchange with Dantui People after the NPC is full.

## Missing English text in the difficulty area

The earlier save inspection located three components in overworld region `region/r.62.-1.mca`. These components have no fallback. The original English files do not define the following keys.

| Object | Coordinates (X Y Z) | Missing key |
| --- | --- | --- |
| Lectern, written book, page 1 | `32177 257 -468` | `ctt_Difficulty_Block_1` |
| Sign, front line 1 | `32177 258 -475` | `ctt_Difficulty_Sign_221` |
| Sign, front line 2 | `32177 258 -475` | `ctt_Difficulty_Sign_222` |

Players may see the identifiers. The intended wording requires confirmation from the map author. No replacement text was invented.

## Subtitle playback

The [subtitle index](Subtitle-Index.csv) lists 49 groups across 22 functions. The groups contain 1,011 commands. Each group shares a function, execution condition and audience, with at least one associated speaker label. Of these groups, 47 contain different texts and 30 contain multiple labels. A later subtitle may replace an earlier one. The static scan cannot establish whether both commands run in the same tick.

| Priority | Function and lines | Playback check |
| --- | --- | --- |
| 1 | `boss12_electrium.mcfunction` 914–915 and 920–921 | At `#Phase2 DungeonScores matches 780`, check whether Henry overwrites Electrium. Intervening score checks use 880. |
| 2 | `scenes/heart_of_otherside_act_7_epilogue.mcfunction` 345 and 373 | At `#HOOS_Act7 GameScores matches 3740`, check the turns for Swan and Moose. |
| 3 | `scenes/valentines_mission/valentines_act_4a_petal_park_two.mcfunction` 138–1357 | At timer 3020, 103 commands contain 101 distinct texts. Check the dispatcher and score changes. |

The largest group contains 145 subtitle commands in `valentines_act_4b_soap_opera.mcfunction` at timer 2420. The earlier scan found no direct caller in the map namespace. Confirm reachability first.

## Reproduction and limits

Run [audit_dialogue.py](../audit_dialogue.py) as described in the [README](../README.md). It reads the original ZIP and the current language files. It checks visible components, excluding hover-only text. It pairs a subtitle with the latest preceding title in the same function with the same condition and audience. It reads the original chat commands without applying proposed map fixes.

The scan found 3,269 bracketed chat labels and 6,146 associated subtitle labels. These include 739 anonymous or selector-based labels. The remaining 1,517 subtitles include announcements and cases with no matching title. An earlier review associated 6,541 subtitles with labels. The stricter matching rule leaves 395 more for manual review. No live gameplay test was performed. The audit does not scan region files or prove full coverage of hard-coded world text. The 746 world entries require matching translation keys in the world.
