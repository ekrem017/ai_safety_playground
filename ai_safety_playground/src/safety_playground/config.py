"""Proje ayarları.

Eşik değerleri tek yerde tutulur; böylece kodun içinde "sihirli sayılar" olmaz.
"""

# Risk puanı bu değere eşit veya büyükse içerik ENGELLENİR.
BLOCK_THRESHOLD = 0.8

# Risk puanı bu değere eşit veya büyükse (ve BLOCK değilse) içerik MASKELENİR.
MASK_THRESHOLD = 0.4

# Maskelenen verilerin yerine yazılacak metin.
MASK_TEXT = "[MASKELENDI]"
