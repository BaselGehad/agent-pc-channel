# Agent PC Channel

Give any AI agent a way to run commands on your Windows PC, while you watch every one of them.

This is a small, readable Python script. It opens a local HTTP server on `127.0.0.1:8787`, and it opens a tunnel when you ask for one from the page. Nothing runs unless you start it, and everything stops when you close the window.

Nothing here is tied to one agent. The page shows the link and the token, and any agent that can send an HTTP request can use them.

## How it works

1. Double-click `start.bat`.
2. It checks the computer step by step and tells you what it finds:
   - **Python 3.** If it is missing, it asks you first. Only if you say yes does it download the official installer from python.org and install it.
   - **cloudflared**, the Cloudflare tunnel program. Same deal: it asks before downloading.
   - **ngrok**, the second tunnel program. Optional. ngrok needs a free account: create one at <https://dashboard.ngrok.com>, copy your authtoken, and run `ngrok config add-authtoken YOUR_TOKEN` once in this folder. That token stays on the machine; it is not part of what the page sets up.
3. It starts the bridge and opens the page on `127.0.0.1:8787` by itself.

The page also checks the three things it needs and shows each one as found or missing: **Python**, **cloudflared.exe**, **ngrok.exe**. A missing one comes with its official download link, and the button for that agent stays closed until it is there. Press **check again** after installing, no restart needed. The page never downloads or installs anything by itself.

## The page

**Pick an agent.** The home screen has one card per agent, with the tunnel it uses:

| Card | Default tunnel | Link you get |
| --- | --- | --- |
| **Instinct** | Cloudflare quick tunnel (`cloudflared`) | `https://something.trycloudflare.com` |
| **Muse** | ngrok (`ngrok http`) | `https://something.ngrok-free.app` |

The tunnel is not fixed to one agent: **ngrok works for both**, so it is a full stand-in for cloudflared. If you pick Instinct and `cloudflared.exe` is not on the machine, the page opens the channel on ngrok and says so. An agent's button only stays closed when neither tunnel program is there. On the channel screen you can switch the tunnel by hand (Cloudflare or ngrok); the choice lasts for that channel and nothing is saved, so every run starts from the default again.

**The channel.** Picking an agent opens its tunnel and shows the link, the token, and the exact request to send. The back arrow returns to the home screen at any time.

**Settings are fixed.** Every run starts from the same preset, and the channel screen shows it read-only:

```
tunnel    cloudflared for Instinct, ngrok for Muse
port      8787
token     new one for every channel
tunnel    starts by itself when you pick the agent
```

**A new channel.** "New channel" closes the current one and opens a fresh one: a new token and a new link. The program keeps running. Only one channel is open at a time, so opening a channel for the other agent closes the first one.

**Closing.** "Close channel" stops the tunnel and the link dies at once.

## How the agent talks to it

```
POST https://your-link
Header:  X-Token: <your token>
Header:  Content-Type: application/json
Body:    {"cmd": "dir"}
```

and it gets back `{"rc": 0, "out": "...", "err": "..."}`.

The page also has a ready-written message with the link, the token and these lines: press *copy the message for your agent* and send it as it is.

## What you can see

Every command the agent sends is printed in the bridge window, in the page, and appended to `commands.log`. If you do not like what you see, close the channel.

## Security, honestly

- Anyone with a link and the token can run commands as you. That is what the tool is for. Treat the token like a password.
- Tunnel links are temporary. Closing the channel ends one, and so does closing the bridge window. An ngrok free link changes every time it starts, so an old one never comes back.
- Keep `token.txt` and `panel.key` out of git. They are already in `.gitignore`.
- The bridge listens on `127.0.0.1` only. It is unreachable from the network until a tunnel is running.
- Do not run it on a machine you do not own or administer.

## What you need

- Windows 10 or 11.
- Nothing else. `start.bat` offers to install Python 3, to download cloudflared, and to download ngrok. If you say no, it tells you what to do by hand and stops without changing anything.

---

# Agent PC Channel — بالعربي

خلي أي مساعد ذكي (أي إيجنت) ينفّذ أوامر على كمبيوترك وانت شايف كل أمر بيتنفذ.

ده سكربت بايثون صغير وواضح. بيفتح سيرفر محلي على `127.0.0.1:8787`، وبيفتح نفق لما تطلب من الصفحة. مفيش حاجة بتشتغل غير لما تشغّلها، وكل حاجة بتقف لما تقفل النافذة.

مفيش حاجة هنا مربوطة بمساعد واحد. الصفحة بتعرض اللينك والتوكن، وأي مساعد يعرف يبعت طلب HTTP يقدر يستخدمهم.

## بيشتغل إزاي

1. دوس دبل كيك على `start.bat`.
2. بيشيّك على الجهاز خطوة خطوة ويقولك لقى إيه:
   - **بايثون 3**: لو مش موجود بيسألك الأول، ومش بينزّله غير لما توافق.
   - **cloudflared** بتاع كلاودفلير: نفس الكلام، بيسألك قبل ما ينزّل.
   - **ngrok** النفق التاني (اختياري). محتاج حساب مجاني: اعمل حساب على <https://dashboard.ngrok.com>، انسخ الـauthtoken، وشغّل مرة واحدة في الفولدر ده:
     `ngrok config add-authtoken YOUR_TOKEN`
     التوكن ده بيفضل على الجهاز، ومش جزء من اللي الصفحة بتظبطه.
3. بيشغّل البريدج ويفتح الصفحة على `127.0.0.1:8787` لوحده.

والصفحة كمان بتفحص التلاتة اللي محتاجاهم وبتقولك كل واحد موجود ولا ناقص: **بايثون**، **cloudflared.exe**، **ngrok.exe**. والناقص جنبه لينك التحميل الرسمي، وزرار الإيجنت بيفضل مقفول لحد ما يتحمّل. دوس **افحص تاني** بعد ما تسطّب، من غير ما تعيد تشغيل حاجة. والصفحة عمرها ما بتنزّل أو بتثبّت أي حاجة لوحدها.

## الصفحة

**اختار الإيجنت.** الصفحة الرئيسية فيها كارت لكل إيجنت مع النفق بتاعه:

| الكارت | النفق الافتراضي | اللينك |
| --- | --- | --- |
| **Instinct** | كلاودفلير (`cloudflared`) | `https://something.trycloudflare.com` |
| **Muse** | ngrok (`ngrok http`) | `https://something.ngrok-free.app` |

والنفق مش مربوط بإيجنت واحد: **ngrok شغّال للاتنين**، يعني بديل كامل لكلاودفلير. لو اخترت Instinct و`cloudflared.exe` مش موجود على الجهاز، الصفحة بتفتح الشانل على ngrok وبتقول كده. وزرار الإيجنت بيفضل مقفول بس لما مفيش أي أداة نفق متاحة خالص. وفي شاشة الشانل تقدر تغيّر النفق بإيدك (كلاودفلير أو ngrok)؛ الاختيار بيفضل للشانل ده بس ومفيش حفظ، فكل تشغيل بيبدأ من الافتراضي.

**الشانل.** أول ما تختار إيجنت، نفقـه بيفتح، والصفحة بتعرض اللينك والتوكن والطلب اللي بيتبعت بالظبط. وسهم الرجوع فوق بيرجّعك للصفحة الرئيسية في أي وقت.

**الإعدادات ثابتة.** كل تشغيل بيبدأ من نفس الـpreset، وشاشة الشانل بتعرضه للعرض بس:

```
النفق     كلاودفلير لإنستنكت، وngrok لميوز
البورت    8787
التوكن    جديد مع كل شانل
النفق     بيفتح لوحده أول ما تختار الإيجنت
```

**شانل جديد.** الزرار بيقفل الشانل الحالي ويفتح واحد جديد: توكن جديد ولينك جديد، والبرنامج بيفضل شغّال. وفي نفس الوقت شانل واحد بس شغّال، فلو فتحت شانل للإيجنت التاني، الأول بيتقفل.

**القفل.** "اقفل الشانل" بيوقف النفق واللينك بيموت على طول.

## المساعد بيتكلم معاه إزاي

```
POST https://your-link
Header:  X-Token: <your token>
Header:  Content-Type: application/json
Body:    {"cmd": "dir"}
```

والرد `{"rc": 0, "out": "...", "err": "..."}`.

وفي الصفحة رسالة جاهزة فيها اللينك والتوكن والسطور دي: دوس *انسخ رسالة جاهزة للمساعد* وابعتها زي ما هي.

## اللي بتشوفه

كل أمر بيوصل بيتطبع في نافذة البريدج، وفي الصفحة، وبيتسجل في `commands.log`. ولو مش عاجبك حاجة، اقفل الشانل.

## الأمان بصراحة

- أي حد معاه لينك وتوكن يقدر ينفذ أوامر على جهازك. ده الغرض من الأداة، فخد بالك من التوكن زي الباسورد.
- لينكات النفق مؤقتة. قفل الشانل بيقفلها، وقفل نافذة البريدج كذلك. ولينك ngrok المجاني بيتغيّر كل مرة، فالقديم مش بيرجع.
- متحطش `token.txt` ولا `panel.key` على جيت هاب. هما أصلاً في `.gitignore`.
- السكربت بيسمع على `127.0.0.1` بس، ومش بيتعرض على الشبكة غير لما يكون فيه نفق شغّال.
- متشغّلوش على جهاز مش بتاعك أو مش مسؤول عنه.

## اللي محتاجه

- ويندوز 10 أو 11.
- مش محتاج حاجة تانية. `start.bat` بيعرض عليك تسطيب بايثون 3 وتنزيل cloudflared وngrok. ولو قلت لأ، بيقولك تعمل إيه بإيدك ويقف من غير ما يغيّر أي حاجة.
