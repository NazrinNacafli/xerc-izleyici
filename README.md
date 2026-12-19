# Xərc izləyici

Gün ərzində xərci Telegram-da yazıram. Bot xərcləri kateqoriyalar üzrə toplayır və növbəti ayın ilk günü saat 09:00-dan etibarən (Bakı vaxtı) şəxsi söhbətimə hesabat göndərir. Ay tamamlanmadan da cari cəmi istəmək olur. Avtomatik hesabat ən azı bir aktiv xərci olan aylar üçün göndərilir.

**Fərdi fəaliyyət**  
**Tələbələr** — Aysel Eyvazova, Nəzrin Nəcəfli  
**Bot** — @MenimXercBot
**Repo** — https://github.com/NazrinNacafli/xerc-izleyici

GitHub reposunu yaratdım, layihəni repoya göndərdim və Ubuntu VM-də Docker ilə işə saldım. Telegram-da xərc əlavə etməyi və aylıq hesabatı yoxladım. VM-i restart etdikdən sonra bot avtomatik işə düşdü və əvvəlki xərc hesabatda qaldı.

## Hansı fayl nə edir?

| Fayl | İşi |
| --- | --- |
| `bot.py` | Telegram əmrlərini, giriş icazəsini, məbləğin yoxlanmasını və hesabatın vaxtını idarə edir |
| `storage.py` | SQLite cədvəllərini yaradır, xərcləri saxlayır və toplayır |
| `telegram_api.py` | Telegram Bot API-yə `getUpdates` və `sendMessage` sorğuları göndərir |
| `get_chat_id.py` | İlk quraşdırmada sənin şəxsi Telegram ID-ni terminalda tapır |
| `Dockerfile` və `docker-compose.yml` | Python mühitini, botun avtomatik başlamasını və SQLite üçün volume-u qurur |
| `.env.example` | Konfiqurasiyanın token olmadan göstərilən nümunəsi |
| `tests/` və `.github/workflows/ci.yml` | Python testləri və GitHub Actions-da Compose yoxlaması ilə Docker image qurulması |

## Ubuntu VM-də işə salmaq

Ətraflı addımlar, BotFather, GitHub-a push və təqdimat ssenarisi [ilk quraşdırma təlimatındadır](docs/QURASDIRMA.md).

1. Ubuntu VM-də Git, Docker Engine və Docker Compose əlçatan olsun.
2. Layihə qovluğunda bu əmrləri icra et.

   ```bash
   cp .env.example .env
   chmod 600 .env
   nano .env
   ```

3. `BOT_TOKEN=` qarşısına BotFather tokenini yaz. `ALLOWED_CHAT_ID=` hələ boş qala bilər. Sonra aşağıdakı əmri icra et və terminalın göstərdiyi `/id KOD` mesajını **öz botuna** göndər.

   ```bash
   sudo docker compose run --rm bot python get_chat_id.py
   ```

4. Terminalda çıxan `ALLOWED_CHAT_ID=...` sətrini `nano .env` ilə öz faylına yaz. Botu işə sal.

   ```bash
   sudo systemctl enable --now docker
   sudo docker compose up -d --build
   sudo docker compose ps
   sudo docker compose logs --tail=30 bot
   ```

5. Telegram-da öz botuna `/start` yaz. Menyu görünəndən sonra aşağıdakı əmrləri yoxla.

## Telegram əmrləri

| Əmr və ya düymə | Nəticə |
| --- | --- |
| `/xerc 12,50 market süd və çörək` | 12,50 ₼ məbləğini Market kateqoriyasına yazır |
| `/xerc 2.80 neqliyyat` | Qeydsiz xərc əlavə edir. Vergül və nöqtə qəbul olunur |
| `/today` və ya **Bu gün** | Bugünkü cəmi və ən yeni 10 qeydi göstərir |
| `/report` və ya **Bu ay** | Cari ayın kateqoriyalar üzrə cəmini göstərir |
| `/report 2026-12` | Göstərilən ayı hesablayır |
| `/recent` və ya **Son xərclər** | Son 10 xərci tarix və qeyd nömrəsi ilə göstərir |
| `/budget 200` | Cari ay üçün 200 ₼ xərc limiti təyin edir və ya əvvəlki limiti yeniləyir |
| `/budget` və ya **Büdcə** | Cari ayın limitini, xərclənən və qalan məbləği göstərir |
| `/delete 1` | 1 nömrəli xərci siyahıdan və hesablamalardan çıxarır |
| `/help` və ya **Kömək** | Nümunə əmrləri göstərir |

Kateqoriya kodları `market`, `yemek`, `neqliyyat`, `hesab`, `saglamliq`, `geyim`, `eglence`, `diger`.

## Arxitektura

![Xərc izləyicisinin arxitekturası](docs/arxitektura.png)

- **Başlanğıc.** Ubuntu açılarkən Docker servisi başlayır. `restart: unless-stopped` siyasəti aktiv bot konteynerini avtomatik qaldırır.
- **Mesajlar.** Python konteyneri Telegram-dan yenilikləri HTTPS ilə soruşur (long polling). Cavabı `sendMessage` ilə həmin şəxsi söhbətə qaytarır. VM-də bot üçün giriş portu açmağa ehtiyac yoxdur.
- **Saxlama.** SQLite faylı Docker volume-dakı `/data/expenses.db` ünvanındadır. Məbləğ tam qəpiklə saxlanır. Məsələn, 12,50 ₼ üçün 1250 yazılır.
- **Aylıq hesabat.** Bot periodik olaraq bağlanmış ayları yoxlayır. Vaxtı çatdıqda və Telegram göndərişi təsdiqlədikdə həmin ayı SQLite-da göndərilmiş kimi qeyd edir. VM həmin vaxt sönülü olubsa, bot yenidən qoşulanda qeydi olan və hesabatı göndərilməmiş ayları tapır. Telegram mesajı qəbul etdikdən dərhal sonra, SQLite qeydi yazılmamış proses kəsilsə, hesabat bir dəfə təkrar gələ bilər.
- **Giriş icazəsi.** Bot yalnız `ALLOWED_CHAT_ID` ilə uyğun şəxsi söhbəti və göndərəni qəbul edir. Xərc qeydləri volume-da, token isə VM-dəki `.env` faylında qalır.

## Yoxlama

```bash
python3 -m unittest discover -s tests -v
```

GitHub Actions hər push və pull request zamanı testləri işlədir, Compose konfiqurasiyasını yoxlayır və Docker image-ı qurur. VM-ə yeniləməni tətbiq etmək üçün VM-də `git pull` və `sudo docker compose up -d --build` işlət.

`sudo docker compose up -d --build` mövcud volume-u saxlayır. `docker compose down -v` bu volume-u xərclərlə birlikdə silir. Eyni Telegram tokeni ilə botun bir instansiyasını işlət.

[Telegram Bot API](https://core.telegram.org/bots/api) · [Docker restart siyasəti](https://docs.docker.com/engine/containers/start-containers-automatically/)
