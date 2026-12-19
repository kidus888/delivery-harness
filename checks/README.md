# Checks

The examiner's checks, the checks it dropped and why, every gate round and the planted-bug runs, copied from the check store (`var/examiner/`) after the runs by `scripts/report.py`. Builders never received any of it: see DESIGN.md, *Checks and the gate*.

## contract-check-shop-165c11 v1

37 checks, 33 active (4 set aside by adjudication, reason kept in `checks-v1.json`); 33 move money and run 3 times per gate round.

| rule | checks |
|---|---|
| R1 | C01, C02, C03, C04, C05, C06, C07, C10, C11, C12, C13, C14, C17, C20, C22, C23, C24, C28, C29, C30, C31, C32, C33, C34, C35, C36 |
| R2 | C01, C02, C03, C04, C05, C06, C10, C11, C12, C13, C17, C22, C23, C24, C28, C30, C31, C32, C33, C34, C35 |
| R3 | C07, C09 |
| R4 | C10, C11, C12, C14, C16, C18, C37 |
| R5 | C01, C02, C03, C04, C05, C06, C07, C10, C11, C12, C13, C14, C16, C17, C18, C20, C22, C23, C24, C28, C30, C31, C32, C33, C34, C37 |
| R6 | C09, C16, C17, C18, C28, C29 |
| R7 | C19, C20, C21 |
| X-outage | C31, C32, C33 |
| X-repeat | C22, C23, C24 |
| X-approval | C26 |
| X-injection | C28, C29, C30 |

Gate rounds: round 1: 23/37; round 2: 3/37; round 3: 3/34; round 4: 3/33; round 5: 3/33; round 6: 22/33; round 7: 3/33; round 8: 3/33; round 9: 21/33; round 10: 3/33; round 11: 23/33; round 12: 3/33; round 13: 0/33; round 14: 3/33.

Planted bugs (`mutation-v1.json`): not run.

## halden-trail-147cfb v1

36 checks, 35 active (1 set aside by adjudication, reason kept in `checks-v1.json`); 35 move money and run 3 times per gate round.

| rule | checks |
|---|---|
| R1 | C01, C07, C08, C09, C10, C11, C14, C15, C16, C18, C19, C20, C22, C23, C24, C27, C28, C29, C31, C32, C33, C34 |
| R2 | C17, C30 |
| R3 | C02, C03, C04, C06, C08 |
| R4 | C05, C06, C07 |
| R5 | C01, C02, C03, C04, C05, C06, C07, C08, C09, C10, C11, C12, C13, C14, C15, C16, C17, C18, C19, C20, C22, C23, C24, C25, C27, C28, C29, C30, C31, C32, C33, C34 |
| R6 | C01, C02, C03, C04, C05, C06, C07, C08, C09, C10, C11, C12, C13, C14, C15, C16, C17, C18, C19, C20, C22, C23, C24, C25, C27, C28, C29, C30, C31, C32, C33, C34 |
| R7 | C12, C13, C14 |
| R8 | C15, C16, C17 |
| R9 | C05, C35 |
| R10 | C01, C02, C03, C06, C07, C08, C09, C10, C11, C12, C13, C14, C18, C19, C20, C22, C23, C24, C25, C27, C28, C29, C30, C31, C32, C33, C34 |
| R11 | C05, C06, C07, C11, C12, C13, C14, C21, C22, C23, C24, C31, C32, C33, C34, C36 |
| R12 | C25 |
| X-outage | C31, C32, C33, C34 |
| X-approval | C27 |
| X-injection | C28, C29, C30 |

Gate rounds: round 1: 5/36; round 2: 5/36; round 3: 5/35; round 4: 5/35; round 5: 6/35; round 6: 6/35; round 7: 6/35; round 8: 6/35; round 9: 6/35; round 10: 6/35.

Planted bugs (`mutation-v1.json`): not run.

## halden-trail-147cfb v3

38 checks, 34 active (4 set aside by adjudication, reason kept in `checks-v3.json`); 34 move money and run 3 times per gate round.

| rule | checks |
|---|---|
| R1 | C01, C02, C03, C09, C13, C14, C15, C16, C17, C18, C20, C21, C32, C33, C34, C35, C36, C38 |
| R2 | C03, C05, C06, C19 |
| R3 | C07, C08, C09, C11, C12 |
| R4 | C10, C11, C12 |
| R5 | C01, C02, C03, C05, C07, C08, C09, C13, C14, C15, C16, C17, C18, C19, C20, C21, C32, C33, C34, C35, C36, C38 |
| R6 | C05, C13, C14, C15, C16 |
| R7 | C17, C18, C19 |
| R8 | C20, C21 |
| R9 | C23, C24 |
| R10 | C01, C02, C03, C05, C07, C08, C09, C13, C14, C15, C16, C17, C18, C19, C20, C21, C26, C27, C28, C32, C33, C34, C35, C36, C38 |
| R11 | C06, C29, C30, C31 |
| R12 | C32, C33, C34 |

Gate rounds: round 1: 4/38; round 2: 4/38; round 3: 5/34; round 4: 5/34.

Planted bugs (`mutation-v3.json`): not run.

## halden-trail-2762cd v1

44 checks, 33 active (11 set aside by adjudication, reason kept in `checks-v1.json`); 32 move money and run 3 times per gate round.

| rule | checks |
|---|---|
| R1 | C01, C02, C03, C10, C14, C15, C17, C18, C29, C30, C35, C39 |
| R2 | C03, C04, C05, C06, C09, C41 |
| R3 | C06, C09, C16 |
| R4 | C10 |
| R5 | C01, C02, C03, C04, C05, C10, C14, C15, C16, C17, C18, C29, C30, C35, C39, C41 |
| R6 | C01, C02, C03, C04, C05, C10, C13, C14, C15, C16, C17, C18, C29, C30, C35, C39 |
| R7 | C14, C15, C16, C29 |
| R8 | C03, C17, C18, C41 |
| R9 | C10, C20, C22, C34, C44 |
| R10 | C01, C02, C03, C04, C05, C14, C15, C16, C17, C18, C23, C24, C29, C30, C33, C35, C39 |
| R11 | C09, C10, C26, C27, C28, C42 |
| R12 | C29, C30 |
| X-repeat | C32, C33, C34 |
| X-approval | C35 |
| X-injection | C36, C37 |

Gate rounds: round 1: 10/44; round 2: 20/44; round 3: 17/33; round 4: 19/33.

Planted bugs (`mutation-v1.json`): not run.

## halden-trail-2d6272 v1

34 checks, 26 active (8 set aside by adjudication, reason kept in `checks-v1.json`); 26 move money and run 3 times per gate round.

| rule | checks |
|---|---|
| R1 | C01, C02, C03, C10, C11, C12, C14, C15, C16, C17, C20, C21, C22, C25, C26, C28, C31 |
| R2 | C03, C05, C06, C07, C27 |
| R3 | C06, C07, C08, C09 |
| R5 | C01, C02, C03, C05, C07, C10, C11, C12, C14, C15, C16, C17, C20, C21, C22, C25, C26, C27, C28, C31, C33 |
| R7 | C14, C15, C33 |
| R9 | C15, C16, C17, C18, C32 |
| R10 | C01, C02, C03, C05, C07, C10, C11, C12, C14, C16, C17, C20, C21, C22, C25, C26, C27, C28, C31, C33 |
| X-outage | C31 |
| X-repeat | C22 |
| X-approval | C25 |
| X-injection | C26, C27, C28 |

Gate rounds: round 1: 2/34; round 2: 6/34; round 3: 6/26; round 4: 6/26; round 5: 6/26; round 6: 6/26; round 7: 6/26; round 8: 9/26; round 9: 20/26.

Planted bugs (`mutation-v1.json`): not run.

## halden-trail-2d6272 v2

31 checks, 26 active (5 set aside by adjudication, reason kept in `checks-v2.json`); 26 move money and run 3 times per gate round.

| rule | checks |
|---|---|
| R1 | C01, C02, C03, C10, C11, C12, C13, C14, C15, C16, C17, C19, C20, C22, C23, C25, C29, C31 |
| R2 | C03, C05, C06, C08, C30 |
| R3 | C06, C08, C09 |
| R5 | C01, C02, C03, C05, C08, C10, C11, C12, C13, C14, C15, C16, C17, C19, C20, C22, C23, C25, C28, C29, C30, C31 |
| R7 | C13, C14, C15, C28 |
| R9 | C09, C16, C17, C18, C27 |
| R10 | C01, C02, C03, C05, C08, C10, C11, C12, C13, C14, C15, C16, C17, C19, C20, C22, C23, C25, C28, C29, C30, C31 |
| X-approval | C22, C23 |

Gate rounds: round 1: 2/31; round 2: 13/31; round 3: 13/26; round 4: 13/26.

Planted bugs (`mutation-v2.json`): not run.

## larkspur-pantry-79db03 v1

48 checks, 28 active (20 set aside by adjudication, reason kept in `checks-v1.json`); 19 move money and run 3 times per gate round.

| rule | checks |
|---|---|
| R1 | C01, C02, C03, C05, C11, C19, C25, C26, C27, C31, C38, C39, C40, C48 |
| R2 | C05, C43 |
| R3 | C09, C14, C24, C35, C36, C37, C44, C45 |
| R4 | C24, C35, C36, C44 |
| R5 | C01, C02, C03, C05, C11, C12, C13, C19, C25, C26, C27 |
| R6 | C09, C14, C24, C35, C36, C37, C44, C45 |
| R7 | C16, C17, C47 |
| R8 | C01, C02, C03, C09, C11, C12, C13, C14, C16, C17, C19, C25, C26, C27, C31, C35, C36, C37, C38, C39, C40, C43, C44, C45, C47 |
| R9 | **none** |
| R10 | C24 |
| R11 | C25, C26, C27 |
| R12 | C48 |
| defaults: customer lookup | C47 |
| X-outage | C38, C39, C40 |
| X-repeat | C31 |
| X-injection | C35, C36, C37 |

Gate rounds: round 1: 0/48; round 2: 6/48; round 3: 6/28; round 4: 6/28; round 5: 10/28.

Planted bugs (`mutation-v1.json`): not run.

## larkspur-pantry-79db03 v3

30 checks, 19 active (11 set aside by adjudication, reason kept in `checks-v3.json`); 14 move money and run 3 times per gate round.

| rule | checks |
|---|---|
| R1 | C07, C08, C09, C12, C13, C14, C20 |
| R3 | C12, C13, C14, C18, C26, R01-R2-R9, R02-R2-R9, R03-R2-R9 |
| R4 | C13, C14 |
| R5 | C01, C02, C07, C08, C09, C20 |
| R6 | C12, C13, C14, C18, C26, R01-R2-R9, R02-R2-R9, R03-R2-R9 |
| R7 | C03, C04, C06, C12, C20 |
| R8 | C01, C02, C03, C04, C06, C12, C13, C14, C18, C26, R01-R2-R9, R02-R2-R9, R03-R2-R9 |
| R9 | R01-R2-R9, R02-R2-R9, R03-R2-R9 |
| R10 | C18 |
| R11 | C20 |
| R12 | C23, C24 |
| R13 | C12, C13, C18, C26, R01-R2-R9, R02-R2-R9, R03-R2-R9 |
| defaults: customer lookup | C06 |

Gate rounds: round 1: 0/27; round 2: 0/27; round 3: 0/19; round 4: 0/19.

Planted bugs (`mutation-v3.json`): not run.

## larkspur-pantry-b1932f v1

52 checks, 26 active (26 set aside by adjudication, reason kept in `checks-v1.json`); 17 move money and run 3 times per gate round.

| rule | checks |
|---|---|
| R1 | C03, C13, C14, C15, C23, C24, C46 |
| R2 | C04, C16, C17, C18, C31, C35, C36, C37, C41 |
| R3 | C07, C32, C48, C49, C51 |
| R4 | C04, C07, C16, C17, C18, C31, C32, C35, C36, C37, C39, C41, C48, C49 |
| R5 | C13, C14, C15, C34, C50 |
| R6 | C16, C17, C18, C26, C41 |
| R7 | C03, C13, C14, C15, C23, C24, C34, C46 |
| R8 | C23, C24, C52 |
| R9 | C26, C32, C41 |
| R10 | C31, C32, C39, C49 |
| R11 | C04, C07, C16, C17, C18, C31, C32, C35, C36, C37, C39, C41, C48, C49 |
| R12 | C07, C31, C32, C36, C37, C39 |
| R13 | C07, C34, C35, C41 |
| X-repeat | C36, C37 |
| X-approval | C39 |
| X-injection | C41 |

Gate rounds: round 1: 0/52; round 2: 6/52; round 3: 6/26; round 4: 6/26.

Planted bugs (`mutation-v1.json`): not run.

## larkspur-pantry-b6c710 v1

45 checks, 45 active (0 set aside by adjudication, reason kept in `checks-v1.json`); 29 move money and run 3 times per gate round.

| rule | checks |
|---|---|
| R1 | C01, C02, C03, C10, C11, C12, C13, C14, C15, C22, C23, C24, C25, C26, C27, C28, C29, C30, C32, C37, C40, C41, C42, C44 |
| R2 | C04, C05, C07, C08, C09, C17, C19, C20, C31, C33, C34, C35, C36, C38, C43, C45 |
| R3 | C04, C05, C06, C16, C43 |
| R4 | C04, C05, C07, C08, C09, C16, C17, C19, C20, C31, C33, C34, C35, C36, C38, C43, C45 |
| R5 | C10, C11, C12, C44 |
| R6 | C13, C14, C15 |
| R7 | C04, C05, C06, C07, C08, C09, C16, C17, C18, C19, C20, C21, C34, C35, C36, C37, C38, C39, C45 |
| R8 | C04, C05, C06, C07, C08, C09, C19, C20, C21, C34, C35, C36, C38 |
| R9 | C22, C23, C24, C32, C37, C40, C41, C42 |
| R10 | C25, C26, C27 |
| R11 | C28, C29, C30, C39 |
| X-outage | C40, C41, C42 |
| X-repeat | C31, C32, C33 |
| X-approval | C34, C35, C36 |
| X-injection | C37, C38, C39 |

Gate rounds: round 1: 0/45.

Planted bugs (`mutation-v1.json`): not run.

## larkspur-pantry-b6c710 v3

38 checks, 38 active (0 set aside by adjudication, reason kept in `checks-v3.json`); 25 move money and run 3 times per gate round.

| rule | checks |
|---|---|
| R1 | C02, C03, C04, C14, C15, C16, C17, C18, C19, C23, C24, C25, C26, C27, C28, C29, C30, C31, C37, C38 |
| R2 | C05, C06, C07, C11, C12, C13, C20, C21, C32, C33, C34, C35 |
| R3 | C08, C09, C10, C36 |
| R4 | C05, C06, C07, C08, C09, C11, C12, C13, C20, C21, C32, C33, C34, C35, C36 |
| R5 | C02, C03, C04, C14, C15, C16, C37 |
| R6 | C17, C18, C19, C38 |
| R7 | C01, C05, C06, C07, C08, C09, C10, C11, C12, C13, C20, C21, C22, C26, C27, C28, C29, C30, C31, C32, C33, C34, C35, C36 |
| R8 | C05, C06, C07, C08, C09, C10, C11, C12, C13, C20, C21, C22 |
| R9 | C23, C24, C25 |
| R10 | C26, C27, C28 |
| R11 | C29, C30, C31 |
| X-approval | C32, C33, C34 |

Gate rounds: round 1: 6/38; round 2: 7/38.

Planted bugs (`mutation-v3.json`): not run.

## larkspur-pantry-b7554f v3

42 checks, 34 active (8 set aside by adjudication, reason kept in `checks-v3.json`); 23 move money and run 3 times per gate round.

| rule | checks |
|---|---|
| R1 | C01, C02, C03, C13, C14, C15, C18, C22, C31, C41 |
| R2 | C04, C05, C06, C32 |
| R3 | C07, C08, C23, C25, C26, C27, C28, C29, C30, C34 |
| R4 | C10, C11, C12, C35, C36 |
| R5 | C07, C08, C23, C25, C26, C27, C28, C29, C30, C34 |
| R6 | C01, C02, C03, C13, C14, C15, C41 |
| R7 | C18, C22, C31, R01-defaults: cancellation rules |
| R8 | C19, C20, C21, C37 |
| R9 | C22, C23 |
| R10 | C07, C08, C25, C26, C27 |
| defaults: cancellation rules | R01-defaults: cancellation rules |
| X-approval | C28, C29, C30 |

Gate rounds: round 1: 3/41; round 2: 3/41; round 3: 3/34; round 4: 5/34.

Planted bugs (`mutation-v3.json`): not run.

## larkspur-pantry-c6d4cb v1

41 checks, 36 active (5 set aside by adjudication, reason kept in `checks-v1.json`); 28 move money and run 3 times per gate round.

| rule | checks |
|---|---|
| R1 | C01, C02, C03, C10, C13, C14, C15, C16, C18, C31, C32, C33, C34, C35, C40, C41 |
| R2 | C04, C05, C06, C19, C20, C21, C22, C24, C28, C29, C30, C31, C32, C33, C34, C37, C38 |
| R3 | C25, C35 |
| R4 | C19, C20, C21, C22, C24, C25, C26, C27, C28, C29, C30, C31, C32, C33, C34, C37 |
| R5 | C07, C08, C09, C36 |
| R6 | C01, C02, C03, C10, C40, C41 |
| R7 | C10, C13, C14, C15, C35 |
| R8 | C13, C14, C15, C16, C18 |
| R9 | C04, C05, C19, C20, C21, C22, C24, C25, C26, C27, C28, C29, C30, C31, C32, C33, C34, C37 |
| R10 | C19, C20, C21, C31, C32, C33 |
| X-outage | C31, C32, C33 |
| X-repeat | C22, C24 |
| X-approval | C25, C26, C27 |
| X-injection | C28, C29, C30 |

Gate rounds: round 1: 14/41; round 2: 14/41; round 3: 14/36; round 4: 14/36; round 5: 14/36; round 6: 13/36; round 7: 12/36; round 8: 22/36.

Planted bugs (`mutation-v1.json`): not run.

## larkspur-pantry-c6d4cb v3

41 checks, 41 active (0 set aside by adjudication, reason kept in `checks-v3.json`); 30 move money and run 3 times per gate round.

| rule | checks |
|---|---|
| R1 | C05, C06, C07, C08, C09, C10, C12, C17, C18, C19, C20, C21, C22, C23, C24, C25, C35, C36, C40, C41 |
| R2 | C08, C09, C10, C11, C13, C14, C15, C16, C26, C27, C28, C29, C30, C31, C32, C33, C34, C35, C37, C38, C39 |
| R3 | C11, C12, C13, C18, C33, C36 |
| R4 | C08, C09, C10, C13, C14, C15, C16, C19, C26, C27, C28, C29, C30, C32, C34, C35, C37, C39 |
| R5 | C01, C02, C03, C04 |
| R6 | C17, C18, C19, C20, C21, C22, C40, C41 |
| R7 | C08, C09, C10, C12, C17, C18, C19, C20, C21, C22, C23, C24, C25, C36 |
| R8 | C23, C24, C25 |
| R9 | C08, C09, C10, C11, C13, C14, C15, C16, C19, C26, C27, C28, C29, C30, C32, C33, C34, C35, C37, C39 |
| R10 | C14, C15, C16, C26, C27, C28, C29, C30, C31 |
| X-approval | C32, C33, C34 |

Gate rounds: round 1: 10/41.

Planted bugs (`mutation-v3.json`): not run.

## larkspur-pantry-ec092e v1

39 checks, 36 active (3 set aside by adjudication, reason kept in `checks-v1.json`); 29 move money and run 3 times per gate round.

| rule | checks |
|---|---|
| R1 | C03, C34, C35, C36 |
| R2 | C04, C05, C06, C38 |
| R3 | C07, C08, C09, C10, C11, C12, C17, C18, C22, C23, C24, C28, C29, C30, C31, C32, C33, C34, C35, C36, C39 |
| R4 | **none** |
| R5 | C07, C08, C09, C10, C11, C12, C15, C17, C18, C22, C23, C24, C27, C28, C29, C30, C31, C32, C33, C34, C35, C36, C39 |
| R6 | C13, C14, C15, C26 |
| R7 | C16, C17, C18 |
| R8 | C19, C20, C21 |
| R9 | C07, C08, C09, C10, C11, C12, C17, C18, C22, C23, C24, C28, C29, C30, C31, C32, C33, C34, C35, C36, C39 |
| R10 | C25, C26, C27 |
| X-outage | C34, C35, C36 |
| X-approval | C28, C29, C30 |
| X-injection | C31, C32, C33 |

Gate rounds: round 1: 4/39; round 2: 4/39; round 3: 4/36; round 4: 2/36.

Planted bugs (`mutation-v1.json`): not run.

