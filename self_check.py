#!/usr/bin/env python3
"""好日子集團資料治理 LAB 自我檢查
用法：python3 self_check.py answers_level1.json
答案檔格式：{"Q1": 123, "Q2": 45, ...}
只會告訴你每題對或錯，不會顯示正確答案。
"""
import hashlib, json, sys, re

SALT = "goodday-dg-2026"
H = {
 "level1": {
  "Q1": "12549c5560309c41",
  "Q2": "261f027fb41c729c",
  "Q3": "74f20a29ca3c3fff",
  "Q4": "c070b26b6a88c4f5",
  "Q5": "83c7fe29d052962a",
  "Q6": "3786be93935a3ae0",
  "Q7": "33de7092869192a2",
  "Q8": "daeb208a3bc3bfb1",
  "Q9": "92bdc24284af559e"
 },
 "level2": {
  "Q1": "bfed49cf6467c54a",
  "Q2": "f9d759d59dca678c",
  "Q3": "2c54b500d320b258",
  "Q4": "df4c7b424f2e644e",
  "Q5": "8c7cd699cf90ecd1",
  "Q6": "930ee6dccfcc0aae",
  "Q7": "0f9481461549af82",
  "Q8": "90ab140e3fe548fa",
  "Q9": "22ec1a599312059d",
  "Q10": "6e1087d1d6f6bdd5"
 },
 "level3": {
  "Q1": "c0ca5b090321778e",
  "Q2": "a3e123c93156cc4f",
  "Q3": "7d79b3a71c86374a",
  "Q4": "49982abe1809d81e",
  "Q5": "7b5e475591fe9bc1",
  "Q6": "40295bd3f5367b21",
  "Q7": "b29601ad39c3dd1d",
  "Q8": "fa633babac8fd133",
  "Q9": "02af3be2b270c2dc",
  "Q10": "cbfa44b59ece8da6"
 }
}


def norm(v):
    s = str(v).strip().upper()
    try:
        f = float(s)
        return str(int(f)) if f == int(f) else f"{f:.1f}"
    except ValueError:
        return s


if len(sys.argv) < 2:
    print(__doc__); sys.exit(1)
path = sys.argv[1]
m = re.search(r"level([123])", path)
if not m:
    print("檔名需包含 level1 / level2 / level3，例如 answers_level2.json"); sys.exit(1)
lv = "level" + m.group(1)
ans = json.load(open(path, encoding="utf-8"))
ok = 0
for q, h in H[lv].items():
    if q not in ans:
        print(f"  {q}  ⬜ 未作答"); continue
    good = hashlib.sha256(f"{SALT}|{lv}|{q}|{norm(ans[q])}".encode()).hexdigest()[:16] == h
    ok += good
    print(f"  {q}  {'✅ 正確' if good else '❌ 再檢查'}")
print(f"\n{lv}：{ok} / {len(H[lv])} 題正確" + ("  🎉 破關！" if ok == len(H[lv]) else ""))
