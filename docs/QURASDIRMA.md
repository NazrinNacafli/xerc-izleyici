# Xərc izləyicisini sıfırdan quraşdır

Bu layihə tapşırığın **2-ci variantıdır** və bir nəfərin istifadəsi üçündür. Öz Telegram botun, GitHub hesabın və Ubuntu VM-ə girişin lazım olacaq. Python-u öz kompüterinə quraşdırmaq istəyə bağlıdır. VM-də Python Docker image-dan gəlir.

## 1. ZIP-i aç və kodu VS Code-da gör

1. `xerc-izleyici.zip` faylını yüklə və arxivdən çıxar.
2. VS Code-da **File → Open Folder** seç və içində `bot.py` olan `xerc-izleyici` qovluğunu aç.
3. Sol paneldə `bot.py`, `storage.py` və `telegram_api.py` fayllarına bax. Bunlar hazır başlanğıc kodudur. Terminala Python kodunu yapışdırmaq əvəzinə, kodu həmin fayllarda oxu və dəyişiklik lazım olduqda faylın özündə et.
4. `README.md` faylının başında adını yaz. Botun adını və repo linkini aşağıdakı addımlardan sonra doldur.

**Terminala yalnız əmrlər yazılır.** VS Code istifadə etmədən də ZIP-i açıb mətn redaktorunda fayllara baxa bilərsən. `.env.example` kimi nöqtə ilə başlayan fayllar qovluq görünüşündə gizli ola bilər.

## 2. Telegram botunu yarat

1. Telegram-da rəsmi [@BotFather](https://t.me/BotFather) hesabını aç.
2. `/newbot` yaz. Görünən ad kimi **Xərc İzləyici** yaza bilərsən.
3. İstifadəçi adı unikal olmalıdır və `bot` ilə bitməlidir. Məsələn, boşdursa, `AydanXercBot` formasında öz adınla bir variant seç.
4. BotFather-in verdiyi tokeni saxla. Onu 6-cı addımda yalnız VM-dəki `.env` faylına yazacaqsan. README-yə botun açıq `@username`-ini əlavə et.

## 3. GitHub-da boş repo aç

1. [GitHub-da yeni repo](https://github.com/new) yaradıb adını `xerc-izleyici` yaz.
2. **Private** seçsən, təhvil zamanı müəllimə **Settings → Collaborators** bölməsindən giriş ver. GitHub-da README, lisenziya və ya gitignore əlavə etmə seçimlərini işarələmədən boş repo yarat.
3. Reponun linkini kopyala. Formatı `https://github.com/GITHUB_ADIN/xerc-izleyici` şəklindədir. Öz linkini README-yə əlavə et.

## 4. Layihəni Ubuntu VM-ə köçür

**VM uzaqdadırsa**, ZIP yükləndikdən sonra öz kompüterinin Terminal və ya PowerShell proqramında aşağıdakı əmrin nümunəsini işlət. `VM_USER` və `VM_IP` əvəzinə sənə verilən məlumatları, lazım gələrsə ZIP-in həqiqi yolunu yaz.

```bash
scp ~/Downloads/xerc-izleyici.zip VM_USER@VM_IP:~/
ssh VM_USER@VM_IP
```

İkinci əmrdən sonra terminal artıq Ubuntu VM-də işləyir. VM-də qrafik interfeys varsa, ZIP-i həmin VM-in brauzerindən yükləmək və ya paylaşılan qovluqla köçürmək də olar. Aşağıdakı nümunə ZIP-in Ubuntu-da sənin əsas qovluğunda olduğunu qəbul edir.

```bash
sudo apt update
sudo apt install -y unzip git gh
cd ~
unzip xerc-izleyici.zip
cd xerc-izleyici
ls -la
```

`ls -la` nəticəsində `bot.py`, `Dockerfile`, `docker-compose.yml` və `.env.example` görünməlidir. README-də məlumatlar hələ boşdursa, `nano README.md` ilə doldur. Nano-da saxlamaq üçün **Ctrl+O**, **Enter**, çıxmaq üçün **Ctrl+X** bas.

## 5. Kodu GitHub-a göndər

Bunları Ubuntu VM-də, `xerc-izleyici` qovluğunda yaz. Ad və e-poçtu öz məlumatlarınla əvəz et. GitHub-da e-poçtunun gizli qalması üçün hesab ayarlarında verilən GitHub `noreply` ünvanından istifadə edə bilərsən.

```bash
git init -b main
git config user.name "AD SOYAD"
git config user.email "GITHUB_EMAIL"
git check-ignore .env
git add .
git status --short
git commit -m "Telegram xərc botunu və Docker konfiqurasiyasını əlavə et"
git remote add origin https://github.com/GITHUB_ADIN/xerc-izleyici.git
gh auth login --hostname github.com --git-protocol https --web
gh auth setup-git
git push -u origin main
```

`git check-ignore .env` nəticəsində `.env` görünürsə, Git onu kənarda saxlayır. `git status --short` siyahısında `.env.example` ola bilər. GitHub girişi üçün terminalın göstərdiyi birdəfəlik kodu öz brauzerində təsdiqlə. Push-dan sonra GitHub-da **Commits** və **Actions** bölmələrinə bax. Fərdi işdə sənin öz commit-in görünəcək.

VM-də GitHub CLI quraşdırılmırsa, reponu GitHub-da yaradıb layihə fayllarını öz kompüterində Git istifadə edərək də eyni qaydada push edə bilərsən.

## 6. Docker-də tokeni və şəxsi Telegram ID-ni bağla

Əvvəl Docker-in mövcud olub-olmadığını yoxla.

```bash
sudo docker --version
sudo docker compose version
```

Hər iki əmr versiya göstərirsə, konfiqurasiyaya keç. Əks halda [Ubuntu üçün Docker Engine](https://docs.docker.com/engine/install/ubuntu/) təlimatının **Install using the apt repository** bölməsində göstərilən əmrləri VM-də icra et. Paket siyahısında `docker-compose-plugin` də olmalıdır.

Layihə qovluğunda bunları yaz.

```bash
cp .env.example .env
chmod 600 .env
nano .env
```

Məzmunu bu formada doldur. `TOKENI_BURAYA_YAZ` yerinə öz tokenini yaz, ikinci sətri hələ boş saxla.

```dotenv
BOT_TOKEN=TOKENI_BURAYA_YAZ
ALLOWED_CHAT_ID=
```

Bu sahəyə rəqəmlərdən ibarət Telegram ID yazılır. Aşağıdakı köməkçini VM-də işə sal.

```bash
sudo docker compose run --rm bot python get_chat_id.py
```

Terminalda `/id` və 6 simvolluq kod görəcəksən. Həmin mesajı olduğu kimi **öz botuna** göndər. İlk dəfə öz botunu açanda Telegram-da **Start** düyməsi çıxa bilər. Sonra terminaldakı `ALLOWED_CHAT_ID=...` sətrini `nano .env` ilə fayla yaz. Tokeni təqdimatda və GitHub-da göstərmə.

## 7. Botu başladıb Telegram-da yoxla

```bash
sudo systemctl enable --now docker
sudo docker compose up -d --build
sudo docker compose ps
sudo docker compose logs --tail=30 bot
```

`ps` cədvəlində `bot` sətrinin statusu **Up** və ya **running** olmalıdır. `-d` konteyneri arxa planda saxlayır, buna görə SSH pəncərəsi bağlananda bot işləyəcək.

Öz botuna ardıcıllıqla yaz və ya göstərilən düyməni bas.

| Telegram-da etdiyin | Gözlənilən cavab |
| --- | --- |
| `/start` | Kömək mətni və üç menyu düyməsi |
| `/xerc 12,50 market süd və çörək` | 12,50 ₼ qeydə alınır |
| `/xerc 2,80 neqliyyat metro` | 2,80 ₼ qeydə alınır |
| **Bu ay** | Bu iki nümunə eyni ayda ilk qeydlərdirsə, cəm 15,30 ₼ göstərilir |
| `/xerc abc market` | Bot məbləği necə yazmağı göstərir |
| **Bu gün** | Bot düzgün əmrlərə cavab verməyə davam edir |

Öz VM-ində restartı yoxlamaq üçün `sudo reboot` işlə, yenidən SSH ilə daxil ol, layihə qovluğuna keç və `sudo docker compose ps` yaz. Sonra **Bu ay** düyməsini bas. Konteyner işə düşməli, yazdığın xərclər hesabatda görünməlidir.

## Problem çıxarsa

| Əlamət | Yoxla |
| --- | --- |
| `.env` faylı tapılmır | `pwd` və `ls -la` ilə layihə qovluğunda olduğunu yoxla |
| Bot `/start` cavabı vermir | `sudo docker compose ps` və `sudo docker compose logs --tail=30 bot` işlə. `.env`-dəki ID-ni köməkçinin terminalda göstərdiyi ID ilə müqayisə et |
| `HTTP 401` | VM-də `.env` faylında tokeni BotFather-dən aldığın tokenlə müqayisə et |
| `HTTP 409` | Eyni tokenlə işləyən ikinci botu və ya əvvəl qurulmuş Telegram webhook-unu yoxla. ID köməkçisi işləyərkən əsas botu `sudo docker compose stop bot` ilə dayandır |
| `.env` dəyişdi | Yeni dəyərləri konteynerə vermək üçün `sudo docker compose up -d --force-recreate` işlə |

## Təqdimatdan qabaq

1. GitHub repo linkini və Telegram botunun `@username`-ini təhvil sənədinə yaz. Repo özəldirsə, müəllimin girişini yoxla.
2. README-də adını, botun adını və repo linkini tamamla. Həqiqətən etdiyin qurma və yoxlama işlərini qeyd et.
3. Təqdimatı aç, tətbiqin problemi və arxitekturasını danış, sonra canlı olaraq iki xərc yaz və **Bu ay** düyməsini bas.
4. Öz VM-də qarşılaşdığın bir çətinliyi və həllini təqdimata əlavə et. Bir nümunə izah mövzusu Bakı vaxtı ilə ayın sərhədinin hesablanmasıdır.
5. Müəllim soruşsa, avtomatik hesabatın vaxtını, SQLite-ın harada saxlandığını, tokenin harada olduğunu və restart siyasətini göstər.

[BotFather təlimatı](https://core.telegram.org/bots/features#botfather) · [GitHub-a yerli kod əlavə etmək](https://docs.github.com/en/migrations/importing-source-code/using-the-command-line-to-import-source-code/adding-locally-hosted-code-to-github)
