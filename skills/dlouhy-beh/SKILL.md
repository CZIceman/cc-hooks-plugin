---
name: dlouhy-beh
description: Práce na hodiny, velké stahování, sestavování nebo běh bez Marka (noc, odchod). Použij, než ho spustíš, a když Marek ohlásí, že odchází nebo jde spát.
---

# Dlouhý běh a běh bez Marka

## Před spuštěním
- První kus práce nech opravdu proběhnout, ne jen nanečisto. Teprve pak slib konec; jinak napiš „běží, odhad X, riziko Y“.
- Zařiď mezipaměť, aby stažené a sestavené zůstalo na disku a další běh bral jen to, co chybí. Než změníš něco, co hotové vrstvy zneplatní, spočítej, kolik se bude stahovat znovu.
- Dlouhé kroky překrývej: s prvním dílem pracuj, zatímco běží další.
- Marek dostane přehled: co běží, odhad konce, co se stane při chybě, kdo koho upozorní, kde bude výsledek.

## Během běhu
- Subagenta a příkaz na pozadí hlídá Claude Code a po konci tě probudí; nekontroluj je.
- Proces na jiném stroji nebo zadání jiné session: `CronCreate` nejvýš po 15 minutách, po konci `CronDelete`. Při probuzení posuzuj skutečný stav (běží proces, přibývá výstup). Zaseklou práci ukonči a zadej znovu; nejde-li to, napiš Markovi přes `PushNotification`.
- Smyčka na pozadí není dohled: padá s procesem a hlídá jen to, co do ní kdo napsal.
- Marka informuj sám, když se stav změní: dokončený díl, chyba, nový odhad.

## Když Marek odchází
Spusť v Bash samotný příkaz `marek-bez-obsluhy`. Riziková akce se pak místo okna hned zamítne s radou, jak pokračovat. Režim zruší jeho další zpráva.
