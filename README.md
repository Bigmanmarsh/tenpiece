# Tenpiece

**Know what you earned, what you spent and what's left. Then hear it from the you at the end of the month.**

**Live, no sign-up: https://tenpiece-b636z.sprites.app**

Built for Fly.io's Hack-mas 2026.

Say it the way you'd tell a friend: `I got 50k from Tunde and spent 8k on food and 2k on transport.` Tenpiece writes down three lines, sorts them, and shows what you've earned, what you've spent and what's left. Ask it "where did my money go?" or "how much did Tunde pay me this year?" and it answers from your own book.

When you've written down a few days, tap "Ring me from later on". Your phone rings and it's you, from the day the money runs out: how long it lasted, where it went, and how much a day would have got you to the end of the month.

It is for people whose money comes in bits: freelancers, traders, anyone paid in crypto. I built it because I'm one of them, and at the end of the year I couldn't say how much I had made.

![Tenpiece](web/share.png)

## Try it in two minutes

There is no sign-up. Turn your sound on. Any currency works.

1. Type or say one sentence: `I got 50k from Tunde and spent 8k on food and 2k on transport.`
2. Ask `how much did I spend on food?` or `what's left?`
3. Tell it about a few other days: `I spent 3k on food 2 days ago`, `I spent 4k on fuel 4 days ago`. Then tap "Ring me from later on" and answer.
4. Ask `Can I buy shoes for 18k?` Two of you ring: one left the shoes, one paid for them, and each says when their money finished.

Or open the example, a made-up person with five weeks already written down.

## The book

- **Several things in one breath.** Who paid you, what you bought and which day all come out of one sentence, typed or spoken.
- **Week, month, year or everything**, with a chart, who paid you, and where it went. Tap a kind of spending to see every line of it.
- **Fix anything.** Undo in the chat, change what kind a line is, remove it, or add one by hand. If the total is off, say `I have 80k left` and it counts from there.
- **Crypto writes itself down.** Paste a public address and payments that land there go in the book as earned, valued in your currency on that day.
- **Yours to keep.** Download it all for Excel.

There is no bank login and nothing to upload. It knows what you tell it.

## Saving for something, if you want to

Name something you want and what it costs. Now each payment comes with a split: what to put aside, what covers your must-pays, what's free. Tenpiece works out the day you'll have it, and the you who got it rings.

![Two of you on the phone](docs/two-of-you.jpg)

Ask "Can I buy a phone for 450k?" and two of you are on the line. One left the phone and got the car on 26 November. The other bought the phone and got it on 2 January. You decide which one to be, and **the other one doesn't disappear.** They live on, on a computer of their own, get every payment you get, and you can ring them months later to see who is winning.

You can save for several things at once. They share one income, so the order never changes the day the last one is paid for, only which one you are holding while you wait.

## Three Sprites, one person

```
                         tenpiece            you, today
                        /        \           page, chat, wallets, SQLite on the durable disk
        fly sprites fork          fly sprites fork
                      /            \
          tenpiece-with            tenpiece-without
          you bought it            you left it
```

- **The two roads are forks of the first.** `deploy.py` sets up one Sprite, then copies the whole machine twice with `fly sprites fork`. The copies are born knowing the key the three of them share, so it is never sent anywhere. The first thing each copy does is forget everybody's plans.
- **When you ask about something, both roads are asked at the same time**, and each works out its own side of the call. The page shows which Sprite each voice lives on.
- **When you choose, the road you didn't take keeps that life in its own diary**, on its own disk. Every payment you get reaches it. It only ever sees amounts and dates, never your name, your goal or what you nearly bought. You can open a road in the browser and see how many lives are going on there.
- **They sleep.** A road wakes when somebody opens the page or a payment lands, and sleeps again after. If one can't be reached, home does its sums and the call goes on.
- **Home wakes itself once an hour** with an automation, looks at the public wallet addresses people added, and sends a notification that you are calling when money lands: "300,000 naira just landed. Move 144,000 for the car now, before anything else."

What a fork doesn't do here: it isn't made fresh for each question. Three Sprites is all the Free plan allows, so many lives share a road.

**Sign-in.** Nobody has to sign in. If you do, [WorkOS AuthKit](engine/accounts.py) handles Google, and your plan and your other lives open on any phone you own. Each sign-in proves itself with a one-time secret (PKCE), so the Sprite holds only a public client id and no WorkOS key. We store a first name and the plan, not the email.

**Connectors.** The server asks its gateway which connectors it may use and switches each feature on or off to match, so there is no key in the code or in this repository. [Deepgram](engine/cloud.py) gives both of you a voice and hears you when you talk. Groq, with OpenRouter behind it, works out what people mean when they talk in their own words ([mind.py](engine/mind.py)). Without Deepgram, the browser's own voice reads the lines.

## Every number on the phone is real

A future you who gets the number wrong is worse than none, so no AI writes the calls or adds anything up. What you earned, spent and have left comes from [`engine/ledger.py`](engine/ledger.py), plain sums over your lines. Dates for something you're saving for come from [`engine/planner.py`](engine/planner.py), which plays out 3,000 ways your months could go and picks a day that 8 in 10 of them reach.

`tests/lives.py` makes random people, random purchases and random paydays, listens to every call, and works out each number again separately. In one run: **702 calls, 2,825 spoken numbers, 0 wrong.** To check the checker, I made the calls lie by a single day, and it caught them.

**The AI never does the maths.** People ramble, use slang and get misheard, so anything that isn't a clear order goes to a model along with a summary of your book, already worked out by our code. It can do two things: pick which of our own questions the person meant, or answer in its own words. Both are checked ([mind.py](engine/mind.py)):

- every number, date and currency in its answer must already be in the book or the conversation. A sentence with anything else is dropped before it's heard;
- it can't claim to have moved, saved or changed anything;
- it can't write anything down by itself. When it had to work out what someone meant, they get a button that asks first.

Clear messages like "I spent 5k on food" never reach the model. When no model answers, plain rules take over, and if they don't understand either, Tenpiece says what it heard and offers buttons instead of guessing. Email addresses, wallet addresses, links and long account numbers are blanked out before anything is sent. Only Groq, which doesn't train on inputs, sees the summary, and that includes names you typed, like who paid you. The free models behind OpenRouter get the message alone. With both connectors off, the typed chat still works.

## Does the saving plan work?

`tests/plans.py` invents 300 people with uneven income and follows each one to their date. It said a plan was possible for 269 of them, and 238 of those (88%) had the money on time. It aims for 8 in 10.

Those people are made up by us. It shows the sums hold together, not that real people will save. One [study](https://clear.dol.gov/study/increasing-saving-behavior-through-age-progressed-renderings-future-self-hershfield-et-al-2011) found that people who saw an older version of themselves chose to put more of their pay towards retirement. Later results are mixed, and nobody has tested Tenpiece that way yet.

## Run it

Python 3.12 or newer.

```
pip install -r requirements.txt
python server.py
```

Open http://localhost:8130. Voice and the AI need a Sprite with those connectors. Everything else works on a laptop.

**On a Sprite** (Sprites 2, with [flyctl](https://fly.io/docs/flyctl/install/) logged in):

```
python deploy/deploy.py YOUR-ORG
```

It creates the first Sprite, forks it into the two roads, sets monthly spend limits before anything runs ($3 for home and $0.75 for each road), adds the hourly automation and says which connectors it found. Run it again to update; plans and diaries are kept. Add `--one` to use a single Sprite, and both roads then live at home.

## Tests

They use only your own computer, with pretend versions of the outside services. Run them from this folder.

| File | Checks | What it covers |
| --- | --- | --- |
| `tests/book.py` | 199 | reading what was earned and spent, the sums, the answers, undo, the call from later on |
| `tests/lives.py` | 33 | the other you, two roads on separate computers, every spoken number |
| `tests/goals.py` | 50 | several goals sharing one income |
| `tests/stress.py` | as long as you like | random people saying and tapping random things: nothing may crash, lose money or say nonsense |
| `tests/attack.py` | 31 | broken requests, wrong types, crowds and races against a real server |
| `tests/names.py` | 56 | goals with awkward names ("a good bike" is not a good month) |
| `tests/opening.py` | 19 | the first sentence, said many ways |
| `tests/brain.py` | 102 | questions, what-ifs, learning, back-dated payments |
| `tests/telegram.py` | 77 | the same agent as a Telegram bot (not switched on) |
| `tests/words.py` | 62 | reading amounts and currencies |
| `tests/wallets.py` | 48 | noticing money in and out, swaps, own transfers |
| `tests/chat.py` | 43 | the chat and reminders |
| `tests/cloud.py` | 88 | the connectors, and 24 ways the model could lie or misbehave |
| `tests/signin.py` | 22 | Google sign-in, run with a WorkOS key and again without one (`bare`, 21) |
| `tests/records.py` | 17 | weekly wallet records |
| `tests/plans.py` | 300 people | whether plans meet their date |

The browser tests (`tests/*page.mjs`, which need Playwright and Edge) click through the real page.

## Limits, plainly

- A saving date is the likely one, not a promise. About 2 in 10 of the futures it tries are later.
- The idea of talking to your future self isn't new. What's ours is that the other you goes on living, with your real paydays.
- It can't see a bank account. If you forget to tell it something, the total is off until you fix it.
- How long the money lasts is worked out from your last 30 days, without rent and other once-a-month things. It needs three days of spending before it says anything.
- It can't move money. You move it, then tap the button.
- Transfers from a wallet that has not been added look like income until you say otherwise.
- Reminders arrive as browser notifications. On an iPhone the site must first be added to the Home Screen.
- It is not investment advice.
