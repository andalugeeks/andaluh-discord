# Andaluh Discord Bot

Transliterate Spanish to Andalûh EPA on Discord Servers with this bot.

[**➕ Add Andaluh to your Discord server**](https://discord.com/oauth2/authorize?client_id=726379785848225793&scope=bot+applications.commands&permissions=536870912)

## Table of Contents

- [Add it to your server](#add-it-to-your-server)
- [Usage](#usage)
- [Host it yourself](#host-it-yourself)
- [Development](#development)
- [Support](#support)
- [Contributing](#contributing)

## Add it to your server

Use [this link](https://discord.com/oauth2/authorize?client_id=726379785848225793&scope=bot+applications.commands&permissions=536870912) to add the bot run by AndaluGeeks. You don't have to host anything, but you need the "Manage Server" permission.

"Manage Webhooks" is optional. With it, the bot posts the transliteration with the name and avatar of the user who called the command, which allows for a more natural conversation. Without it, the bot replies with its own name.

## Usage

* `/andaluh`: Get Andalûh EPA standard transliteration (using 'ç'). It has two parameters:
  * `text`: Text to transliterate
  * `variant [Optional]`: Choose one of the three variants of transliteration instead of 'ç' (zezeo, seseo or heheo)
* Right click on a message > Apps > `Andalûh EPA`: Get the transliteration of that message. Only you can see it.
* `@andaluh help`: Show the help (mention the bot by its name).

Links, mentions, custom emojis and code are left as they are.

## Host it yourself

The text is transliterated by the bot itself with [andaluh-py](https://github.com/andalugeeks/andaluh-py). It is not sent to any other service.

First, create your Discord bot as per the following instructions: https://discordpy.readthedocs.io/en/stable/discord.html

Then copy `.env.example` to `.env` and write your bot token in it:

```
$ cp .env.example .env
$ cat .env
DISCORD_TOKEN={your-bot-token}
```

### With Docker

```
$ docker compose up --build -d
```

### With Python

You need Python 3.9 or later.

```
$ python3 -m venv .venv
$ source .venv/bin/activate
$ pip install -r requirements.txt
$ python3 app/andaluhbot.py
```

The commands are registered in Discord when the bot starts. If they don't show up, restart Discord or mention the bot as its owner: `@andaluh sync`.

### Updating

andaluh-py is installed from the latest version of its repository. A running bot keeps the version it was installed with, so reinstall it to get the changes:

```
$ git pull

# With Docker
$ docker compose build --pull --no-cache && docker compose up -d

# With Python (then restart the bot)
$ pip install --force-reinstall -r requirements.txt
```

## Development

```
$ pip install -r requirements.txt pytest
$ python3 -m pytest
```

## Support

Please [open an issue](https://github.com/andalugeeks/andaluh-discord/issues/new) for support.

## Contributing

Please contribute using [Github Flow](https://guides.github.com/introduction/flow/). Create a branch, add commits, and open a pull request.
