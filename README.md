# Instinct PC Bridge

Let your own Instinct agent run commands on your Windows PC, while you watch every one of them.

This is a small, readable Python script. It opens a local HTTP server on `127.0.0.1:8787`, and you decide when to expose it with a Cloudflare quick tunnel. Nothing runs unless you start it, and everything stops when you close the windows.

## How to run it (one click)

1. Double-click `start.bat`.
2. It checks your computer step by step and tells you what it finds:
   - **Python 3.** If it is missing, it asks you first. Only if you say yes does it download the official installer from python.org and install it.
   - **cloudflared**, the tunnel program. If it is missing, it asks you first. Only if you say yes does it download it, once, into this folder.
   - **Port 8787**, in case an older copy is still running.
3. It starts the bridge and the tunnel, waits for Cloudflare to hand over the public link, then shows you two lines and copies them to your clipboard.
4. It opens a page in your browser with the link, the token, a **ready-written message for your agent**, a **stop tunnel** button, and every command as it arrives.
   Press *copy the message for your agent* and send it as it is: it carries the link, the token, and the two lines that tell the agent how to use them. Nothing else to explain.

```
LINK: https://something-something.trycloudflare.com
TOKEN: xxxxxxxxxxxxxxxxxxxxxxxx
```

Send those two lines to your agent, and never share them with anyone else.

If you would rather drive each part yourself, `start_bridge.bat` and `start_tunnel.bat` still work exactly as before.

## What you need

- Windows 10 or 11.
- Nothing else. `start.bat` offers to install Python 3 and to download cloudflared. If you say no, it tells you what to do by hand and stops without changing anything.

## How the agent talks to it

```
POST https://your-link.trycloudflare.com
Header:  X-Token: <your token>
Header:  Content-Type: application/json
Body:    {"cmd": "dir"}
```

and it gets back `{"rc": 0, "out": "...", "err": "..."}`.

## What you can see

Every command the agent sends is printed in the bridge window, in the panel, and appended to `commands.log`. If you do not like what you see, press **stop tunnel** in the panel, or close the window: the link dies immediately.

## Security, honestly

- Anyone with the link and the token can run commands as you. That is what the tool is for. Treat the token like a password.
- The tunnel link is temporary. The stop button ends it, and so does closing the tunnel window.
- Keep `token.txt` and `panel.key` out of git. They are already in `.gitignore`.
- The bridge listens on `127.0.0.1` only. It is unreachable from the network until the tunnel is running.
- Do not run it on a machine you do not own or administer.

## Stop everything

Press **stop tunnel** in the panel, or close both windows (the bridge and the tunnel). Done.

---

# جسر Instinct للكمبيوتر

ده سكربت بايثون صغير وواضح، بيخلي مساعد Instinct بتاعك ينفذ أوامر على جهازك وانت شايف كل أمر بيتنفذ.

## طريقة التشغيل (دوسة واحدة)

1. دوس دبل كليك على start.bat.
2. بيشيّك على الجهاز خطوة خطوة ويقولك لقى إيه:
   - **بايثون 3**: لو مش موجود، بيسألك الأول. ومش بينزّله غير لما توافق، وبعدها بينزّل الملف الرسمي من python.org.
   - **cloudflared** بتاع النفق: لو مش موجود، بيسألك الأول. ومش بينزّله غير لما توافق، ومرة واحدة بس وبيفضل في الفولدر.
   - **البورت 8787**: لو نسخة قديمة شغالة عليه بيقولك تقفلها الأول.
3. بيشغّل البرنامج والنفق، ويستنى كلاودفلير يدّيه اللينك، وبعدين يعرضلك السطرين وينسخهم على الكليبورد.
4. بيفتحلك صفحة في المتصفح فيها اللينك والتوكن وزرار **قفل النفق**، وكل أمر بيوصل.
   وفيها كمان **رسالة جاهزة للمساعد**: دوس *انسخ الرسالة للمساعد* وابعتها زي ما هي، فيها اللينك والتوكن والسطرين اللي بيقولوا له يعمل إيه. مش محتاج تشرح حاجة.

ابعت السطرين للمساعد بتاعك، ومتشاركهمش مع حد تاني.

ولو بتحب تشغل كل حاجة بإيدك، start_bridge.bat و start_tunnel.bat شغالين زي ما هما.

## اللي محتاجه

- ويندوز 10 أو 11.
- مش محتاج حاجة تانية. start.bat بيعرض عليك تسطيب بايثون 3 وتنزيل cloudflared. ولو قلت لأ، بيقولك تعمل إيه بإيدك ويقف من غير ما يغيّر أي حاجة.

## الأمان بصراحة

- أي حد معاه اللينك والتوكن يقدر ينفذ أوامر على جهازك. ده الغرض من الأداة، فخد بالك من التوكن زي الباسورد.
- اللينك مؤقت، وزرار القفل بيقفله، وكذلك قفل نافذة النفق.
- متحطش token.txt ولا panel.key على جيت هاب، هما أصلاً في .gitignore.
- السكربت بيسمع على 127.0.0.1 بس، ومش بيتعرض على الشبكة غير لما تشغل النفق.

## القفل

دوس زرار **قفل النفق** في اللوحة، أو اقفل النافذتين وخلاص.
