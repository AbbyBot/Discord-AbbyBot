# <p align="center">Discord AbbyBot</p>

<p style="text-align: center;"><strong>Entertainment, Administration, Multilingual, Storytelling, A charismatic survivor girl.</strong></p>
<div align="center">

powered by

![image]( https://img.shields.io/badge/Discord.py-7289DA?style=for-the-badge&logo=discord&logoColor=white)
![image]( https://img.shields.io/badge/Python-3.10.12-3776AB?style=for-the-badge&logo=python&logoColor=white)
![image]( https://img.shields.io/badge/MySQL-brown?style=for-the-badge&logo=mysql&logoColor=white)
![image]( https://img.shields.io/badge/Flask-000000?style=for-the-badge&logo=flask&logoColor=white)
![image]( https://img.shields.io/badge/Krita-203759?style=for-the-badge&logo=krita&logoColor=red)
![image]( https://img.shields.io/badge/dotenv-darkgreen?style=for-the-badge&logo=dotenv&logoColor=EEF37B)
</div>

AbbyBot is a multi-purpose discord application, mainly dedicated to the entertainment and administrative sector.


<p align="center">AbbyBot plays Abigail "Abby" Monroe  as a character, a character designed by 'AstronautMarkus', every action she takes will try to imitate the personality of this fictional character.</p>



## Overview

AbbyBot is an application for Discord (BOT) designed by <a href="https://reyesandfriends.cl/">reyesandfriends.cl</a>, a project that seeks to create a self-sufficient application for the management and entertainment of servers, through the use of `slash_commands`, it also has a multilingual system to switch languages ​​from `English` to `Spanish` and vice versa.


## Bot Features

- **Slash commands:** AbbyBot owns all its commands using `slash_commands` to make it easier for the user to use.
- **Events system:** AbbyBot has an event system where it will respond to the user in different ways if they do a specific thing, such as mentioning it or deleting messages. This system can be disabled by the administrator.
- **Administration system:** `(W.I.P)` is currently still considered a work in development, but will be implemented very soon in its initial phase.
- **Random dialogues:** AbbyBot speaks different words in different languages, has different dialogues in order to attract the user's attention. 
- **'Abigail':** One of AbbyBot's objectives is to present "her" character, each dialogue she has has some story to tell.

## Repository structure

```plaintext
.
├── discord-abbybot/     # Bot source code (entry point: Abby-bot.py)
│   ├── chat_commands/   # Slash commands
│   ├── event_codes/     # Event listeners
│   ├── images/          # Images used by the bot
│   ├── requirements.txt
│   └── .env.example
├── database/
│   ├── schema/          # Table creation scripts
│   └── seed/            # Initial data
├── docs/                # Documentation
├── CONTRIBUTING.md
└── LICENSE
```

## Installation

See [docs/installation.md](docs/installation.md).
