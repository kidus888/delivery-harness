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

