# Stalker-Cam – komentorivikäyttö (tiivistetty)

Tämä on tarkoitettu tilanteisiin, joissa UI:ta ei käytetä tai ajetaan headless-tilassa (SSH, palvelin, automaatio).

---

## 1) Valmistelu (aina kerran per sessio)

```bash
cd ~/camcount
source .venv/bin/activate
```

Varmista kamerat:

```bash
v4l2-ctl --list-devices
```

Tyypillinen laite: `/dev/video0`.

---

## 2) Suositeltu ajotapa (kohdistus + headless + automaattinen näytön pimennys)

```bash
python camcount.py \
  --device /dev/video0 \
  --preview_secs 60 \
  --headless \
  --outdir ./runs/live \
  --blank_after_sec 30
```

---

## 3) Ajo rajatun ajan (esim. 8 h)

```bash
python camcount.py \
  --device /dev/video0 \
  --preview_secs 60 \
  --headless \
  --minutes 480 \
  --outdir ./runs/night \
  --blank_after_sec 30
```

---

## 4) Jatkuva ajo (pysäytys Ctrl+C)

```bash
python camcount.py \
  --device /dev/video0 \
  --preview_secs 60 \
  --headless \
  --outdir ./runs/continuous
```

---

## 5) Live-ikkuna koko ajan (ei headless)

```bash
python camcount.py \
  --device /dev/video0 \
  --outdir ./runs/window
```

Lopetus: paina **q** ikkunassa.

---

## 6) Kevyempi ajo (heikompi CPU / kannettava)

```bash
python camcount.py \
  --device /dev/video0 \
  --width 640 --height 480 \
  --fps 4 \
  --infer_every 3 \
  --conf 0.40 \
  --preview_secs 60 \
  --headless \
  --outdir ./runs/light
```

---

## 7) Tallennuspolitiikan säätö (vähemmän kuvia)

```bash
python camcount.py \
  --device /dev/video0 \
  --headless \
  --outdir ./runs/limited \
  --save_every_sec 300 \
  --max_save_per_id 20 \
  --ttl_sec 1800
```

---

## 8) Mitä syntyy `runs/`-hakemistoon

- `counts.csv` → aikaleimat ja laskurit (uudet / framessa näkyvät)
- `objects/` → kuvat per luokka ja track-ID

---

## 9) Nopea seuranta

```bash
tail -f ./runs/live/counts.csv
```

```bash
find ./runs/live/objects -type f | tail
```

---

## 10) Yleisimmät ongelmat

**Kamera varattu**

```bash
sudo fuser -v /dev/video0
sudo fuser -k /dev/video0
```

**Ei havaintoja**
- laske `--conf` (esim. 0.25)
- varmista valaistus
- pienennä `--infer_every`

**Liikaa vääriä havaintoja**
- nosta `--conf` (0.45–0.55)
- laske FPS

---

## Muistisääntö

> **Preview 60 s → headless → output runs/**

