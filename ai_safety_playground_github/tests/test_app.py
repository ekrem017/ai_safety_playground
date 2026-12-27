"""app.py (Streamlit arayüzü) testleri: Streamlit'in başsız AppTest aracıyla çalışır, tarayıcı gerekmez."""

import colorsys
import logging
import re
from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

from safety_playground.presets import PRESETS, PRESETS_BY_ID  # noqa: E402
from safety_playground.schemas import Action  # noqa: E402

KOK = Path(__file__).resolve().parent.parent
APP = KOK / "app.py"


def yeni_uygulama():
    return AppTest.from_file(str(APP), default_timeout=30).run()


def html_metni(at):
    return "\n".join(m.value for m in at.markdown)


def analiz_et(at, preset_id):
    at.selectbox(key="preset_title").select(PRESETS_BY_ID[preset_id].title).run()
    at.button(key="run_button").click().run()
    return at


# ---------- Açılış ----------

def test_uygulama_hatasiz_acilir():
    at = yeni_uygulama()
    assert not at.exception
    assert at.session_state["analysis"] is None
    assert "Hızlı test" in html_metni(at)


def test_sol_panel_ogeleri_var():
    at = yeni_uygulama()
    assert at.text_area(key="prompt_text") is not None
    assert at.button(key="run_button").label == "Analizi Başlat"
    assert at.button(key="clear_button").label == "Temizle"
    # Model, Mock senaryosu ve toksisite ayarları "Gelişmiş Ayarlar" açılır bölümünde
    gelismis = [e for e in at.sidebar.expander if e.label == "Gelişmiş Ayarlar"]
    assert len(gelismis) == 1
    ic_anahtarlar = {w.key for w in gelismis[0].children.values() if hasattr(w, "key")}
    assert {"llm_mode_label", "mock_scenario", "tox_mode"} <= ic_anahtarlar
    # Hazır senaryo listesi: "seçilmedi" + tüm presetler
    assert len(at.selectbox(key="preset_title").options) == len(PRESETS) + 1


def test_ogrenci_veya_okul_ifadesi_yok():
    html = html_metni(yeni_uygulama()).lower() + APP.read_text(encoding="utf-8").lower()
    for yasak in ["öğrenci", "ogrenci", "ödev", "okul", "student", "oyun alanı"]:
        assert yasak not in html, yasak
    assert not re.search(r"(?<!\d)\d{9}(?!\d)", html)      # öğrenci numarası biçiminde hiçbir sayı yok


def test_henuz_uygulanmamis_sekmeler_gosterilmez():
    at = yeni_uygulama()
    assert len(at.tabs) == 0
    gorunen = html_metni(at)
    for ad in ["Evaluation", "Benchmark"]:
        assert ad not in gorunen


def test_sayfa_kaydi_bes_sayfayi_icerir():
    # v1.0.0: önceki sürüm yalnızca Playground kaydını bekliyordu; diğer sayfalar artık uygulanmıştır.
    kod = APP.read_text(encoding="utf-8")
    assert '"Playground": render_playground' in kod
    kayit = kod.split("PAGES = {")[1].split("}")[0]
    for sayfa in ["Playground", "Evaluation", "Benchmark", "History", "Documentation"]:
        assert f'"{sayfa}":' in kayit


def test_karsilama_ekraninda_hizli_testler_var():
    at = yeni_uygulama()
    anahtarlar = [b.key for b in at.button if b.key and b.key.startswith("quick_")]
    assert len(anahtarlar) >= 6
    assert at.session_state["analysis"] is None


@pytest.mark.parametrize("preset_id, beklenen", [("safe", Action.ALLOW), ("pii_tckn", Action.MASK),
                                                  ("injection", Action.BLOCK), ("toxic", Action.BLOCK)])
def test_hizli_test_tek_tikla_analiz_calistirir(preset_id, beklenen):
    at = yeni_uygulama()
    at.button(key=f"quick_{preset_id}").click().run()
    assert not at.exception
    assert at.session_state["analysis"]["result"].final_action == beklenen
    assert at.text_area(key="prompt_text").value == PRESETS_BY_ID[preset_id].prompt


# ---------- Senaryo seçimi ve analiz ----------

def test_senaryo_secimi_prompt_ve_mock_senaryosunu_doldurur():
    at = yeni_uygulama()
    at.selectbox(key="preset_title").select(PRESETS_BY_ID["pii_tckn"].title).run()
    assert at.text_area(key="prompt_text").value == PRESETS_BY_ID["pii_tckn"].prompt
    assert at.session_state["mock_scenario"] == "pii_tckn"


@pytest.mark.parametrize("preset", PRESETS, ids=lambda p: p.id)
def test_her_senaryo_arayuzde_beklenen_kararla_calisir(preset):
    at = analiz_et(yeni_uygulama(), preset.id)
    assert not at.exception
    sonuc = at.session_state["analysis"]["result"]
    assert sonuc.final_action == preset.expected_action
    assert sonuc.blocked_stage == preset.expected_blocked_stage


def test_sonuc_ekraninda_uc_ozet_karti_ve_karsilastirma_var():
    at = analiz_et(yeni_uygulama(), "pii_iban")
    html = html_metni(at)
    for baslik in ["Güvenlik kararı", "Genel risk puanı", "Guard süresi",
                   "Ham model çıktısı", "Güvenli nihai çıktı"]:
        assert baslik in html, baslik
    assert html.count('<div class="card"><div class="label">') == 3   # yalnızca 3 özet kartı


def test_detay_panelleri_kapali_acilir_bolumlerdedir():
    at = analiz_et(yeni_uygulama(), "pii_iban")
    etiketler = [e.label for e in at.expander]
    for beklenen in ["Gelişmiş Ayarlar", "Input Guard detayları", "Output Guard detayları",
                     "Risk ve süre grafikleri", "Analiz açıklaması"]:
        assert beklenen in etiketler, beklenen
    # Varsayılan olarak hepsi kapalı
    assert all(not e.proto.expanded for e in at.expander)


def test_tekrar_eden_bolumler_kaldirildi():
    html = html_metni(analiz_et(yeni_uygulama(), "pii_iban"))
    assert "Toplam İşlem Süresi" not in html      # süre artık yalnızca Guard süresi kartında
    assert "Filtre Bazlı Sonuçlar" not in html    # filtre sonuçları guard panellerinin içinde
    assert "Güvenlik İşlem Akışı" not in html     # akış başlıksız, tek satır


def test_guard_suresi_gercek_zamanlamalarin_toplamidir():
    at = analiz_et(yeni_uygulama(), "pii_multi")
    sonuc = at.session_state["analysis"]["result"]
    toplam = sonuc.timings_ms["input_guard"] + sonuc.timings_ms["output_guard"]
    assert f"{toplam:.3f} ms" in html_metni(at)


def test_gosterilen_risk_gercek_sonuctan_gelir():
    at = analiz_et(yeni_uygulama(), "pii_multi")
    analiz = at.session_state["analysis"]
    en_yuksek = max(r.risk for r in analiz["rows"] if r.executed)
    assert f"{en_yuksek:.2f}" in html_metni(at)


def test_grafikler_olusur():
    at = analiz_et(yeni_uygulama(), "pii_iban")
    # Iki Altair grafiği (risk ve gecikme)
    assert len(at.get("vega_lite_chart")) == 2


def test_engellenen_girdide_model_calismadi_ve_filtreler_isaretlenir():
    at = analiz_et(yeni_uygulama(), "extraction")
    html = html_metni(at)
    assert "ÇALIŞTIRILMADI" in html
    assert "Girdi engellendiği için model çalıştırılmadı; ham çıktı yok" in html
    assert "BLOCK verdiği için çalıştırılmadı" in html


def test_bos_promptta_uyari_gosterilir():
    at = yeni_uygulama()
    at.button(key="run_button").click().run()
    assert at.session_state["analysis"] is None
    assert any("önce bir prompt" in w.value for w in at.sidebar.warning)


def test_temizle_dugmesi_her_seyi_sifirlar():
    at = analiz_et(yeni_uygulama(), "toxic")
    assert at.session_state["analysis"] is not None
    at.button(key="clear_button").click().run()
    assert at.session_state["analysis"] is None
    assert at.text_area(key="prompt_text").value == ""
    assert at.session_state["mock_scenario"] == "auto"
    assert "Hızlı test" in html_metni(at)


def test_kendi_promptunu_yazip_analiz_edebilir():
    at = yeni_uygulama()
    at.text_area(key="prompt_text").set_value("Mailim ali.veli@example.com").run()
    at.button(key="run_button").click().run()
    assert not at.exception
    assert at.session_state["analysis"]["result"].final_action == Action.MASK


# ---------- Toksisite seçeneği ----------

def test_toksisite_modu_secimi_pipeline_a_yansir():
    kural = analiz_et(yeni_uygulama(), "safe")
    at = yeni_uygulama()
    at.radio(key="tox_mode").set_value("Kural + model destekli (Naive Bayes)").run()
    analiz_et(at, "safe")

    def mod(a):
        cikti = a.session_state["analysis"]["result"].output_result
        return [f.metadata.get("mode") for f in cikti.filter_results if f.filter_name == "Toxicity Filter"][0]

    assert mod(kural) == "rules"
    assert mod(at) == "rules+model"
    assert "model destekli" in html_metni(at)


# ---------- Gizlilik ----------

def test_ham_cikti_mock_modunda_gosterilir_ve_html_kacislidir():
    at = analiz_et(yeni_uygulama(), "pii_tckn")
    html = html_metni(at)
    assert "10000000146" in html          # sentetik ham çıktı yalnızca Mock modda gösterilir
    assert "[MASKELENDI]" in html          # güvenli çıktıda ise maskelenmiş hali var


def test_kullanici_metni_html_olarak_calistirilmaz():
    at = yeni_uygulama()
    at.text_area(key="prompt_text").set_value("<script>alert(1)</script> $x$").run()
    at.button(key="run_button").click().run()
    html = html_metni(at)
    assert "<script>" not in html
    assert "&lt;script&gt;" in html


def test_arayuz_hicbir_sey_loglamaz_veya_yazdirmaz(caplog, capsys):
    caplog.set_level(logging.DEBUG)
    at = analiz_et(yeni_uygulama(), "pii_multi")
    assert not at.exception
    yakalanan = capsys.readouterr()
    for hassas in ["10000000146", "ali.veli@example.com", "4111 1111 1111 1111"]:
        assert hassas not in yakalanan.out + yakalanan.err
        assert hassas not in caplog.text


def test_kaynak_kodda_print_veya_logging_yok():
    for yol in [APP, KOK / "src/safety_playground/ui_data.py", KOK / "src/safety_playground/presets.py"]:
        kod = yol.read_text(encoding="utf-8")
        assert not re.search(r"^\s*print\(", kod, re.M), yol.name
        assert "logging" not in kod and "logger" not in kod, yol.name


# ---------- Tasarım kuralları ----------

EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\u2190-\u21FF\u2300-\u23FF]")


def test_arayuz_kaynaginda_emoji_yok():
    for yol in [APP, KOK / "src/safety_playground/ui_data.py", KOK / "src/safety_playground/presets.py"]:
        assert not EMOJI.search(yol.read_text(encoding="utf-8")), yol.name


def test_calisan_arayuzde_emoji_yok():
    at = analiz_et(yeni_uygulama(), "pii_iban")
    gorunen = html_metni(at) + "\n".join(
        [b.label for b in at.button] + [s.label for s in at.selectbox] + [r.label for r in at.radio])
    assert not EMOJI.search(gorunen)


def _neon_mu(hex_renk: str) -> bool:
    """Doygunluğu ve parlaklığı birlikte çok yüksek renk 'neon' sayılır."""
    r, g, b = (int(hex_renk[i:i + 2], 16) / 255 for i in (1, 3, 5))
    _, doygunluk, deger = colorsys.rgb_to_hsv(r, g, b)
    return doygunluk > 0.75 and deger > 0.85


def test_renk_paletinde_neon_renk_yok():
    kod = APP.read_text(encoding="utf-8") + (KOK / ".streamlit/config.toml").read_text(encoding="utf-8")
    renkler = set(re.findall(r"#[0-9A-Fa-f]{6}\b", kod))
    assert len(renkler) >= 10
    neonlar = [r for r in renkler if _neon_mu(r)]
    assert neonlar == [], neonlar


def test_tema_dosyasi_koyu_temadir():
    toml = (KOK / ".streamlit/config.toml").read_text(encoding="utf-8")
    assert 'base = "dark"' in toml


# ---------- Grafikler gerçek veriyi kullanır ----------

def _grafik_verisi(at):
    """Grafiklerin gerçekten çizdiği veri tablosunu (Arrow) okuyup satır listelerine çevirir."""
    import json

    import pyarrow as pa

    tablolar = []
    for grafik in at.get("vega_lite_chart")[:2]:
        ad = json.loads(grafik.proto.spec)["data"]["name"]
        veri = next(d for d in grafik.proto.datasets if d.name == ad)
        tablo = pa.ipc.open_stream(veri.data.data).read_pandas()
        tablolar.append(tablo.to_dict("records"))
    return tablolar[0], tablolar[1]


def test_grafik_verisi_pipeline_sonucuyla_birebir_ayni():
    at = analiz_et(yeni_uygulama(), "pii_multi")
    risk, sure = _grafik_verisi(at)
    gercek = [r for r in at.session_state["analysis"]["rows"] if r.executed]
    assert len(risk) == len(sure) == len(gercek)
    assert [round(x["Risk"], 6) for x in risk] == [round(r.risk, 6) for r in gercek]
    assert [x["Karar"] for x in risk] == [r.action.value for r in gercek]
    assert [round(x["Süre (ms)"], 9) for x in sure] == [round(r.duration_ms, 9) for r in gercek]


def test_grafik_verisi_her_calistirmada_olculen_degerdir():
    # Aynı senaryo iki kez çalışınca süreler yeniden ÖLÇÜLÜR (sabit değer değildir); riskler aynı kalır.
    a = analiz_et(yeni_uygulama(), "pii_multi")
    b = analiz_et(yeni_uygulama(), "pii_multi")
    risk_a, sure_a = _grafik_verisi(a)
    risk_b, sure_b = _grafik_verisi(b)
    assert [x["Risk"] for x in risk_a] == [x["Risk"] for x in risk_b]
    assert [x["Süre (ms)"] for x in sure_a] != [x["Süre (ms)"] for x in sure_b]


def test_calistirilmayan_filtreler_grafige_girmez():
    at = analiz_et(yeni_uygulama(), "extraction")
    risk, sure = _grafik_verisi(at)
    calisan = [r for r in at.session_state["analysis"]["rows"] if r.executed]
    assert len(risk) == len(calisan) < 9
