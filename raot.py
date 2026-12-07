from __future__ import annotations

from dataclasses import dataclass
import discord
from discord.ext import commands
import duckdb
import json

from app import App, command


class RAOT(commands.Cog):
    @dataclass(frozen=True)
    class DB:
        path: str
        conn: duckdb.DuckDBPyConnection

    @dataclass(frozen=True)
    class Player:
        raot_id: str
        discord_ids: list[str]
        names: list[str]

    @dataclass(frozen=True)
    class Rows:
        rows: list[tuple[str, str, str]]

        def to_players(self) -> list[RAOT.Player]:
            players = {}
            for raot_id, discord_id, name in self.rows:
                if raot_id not in players:
                    players[raot_id] = RAOT.Player(raot_id, [], [])
                if discord_id != '0' and discord_id not in players[raot_id].discord_ids:
                    players[raot_id].discord_ids.append(discord_id)
                if name not in players[raot_id].names:
                    players[raot_id].names.append(name)
            return list(map(lambda raot_id: players[raot_id], players))

        def __iter__(self):
            return iter(self.rows)

    def __init__(self, app: App):
        self.app = app
        self.db: RAOT.DB | None = None
        if 'raot' in self.app.config:
            path = self.app.config['raot'].value(str)
            conn = duckdb.connect(':memory:')
            conn.execute("""
                CREATE TABLE raot 
                  AS SELECT * FROM read_csv(
                    ?,
                    header = true,
                    columns = {
                      'raot_id': 'VARCHAR',
                      'discord_id': 'VARCHAR',
                      'name': 'VARCHAR'
                    }
                  )
                """, [path])
            self.db = RAOT.DB(path, conn)

    def save(self) -> None:
        if self.db is None:
            return
        self.db.conn.sql('SELECT * FROM raot').write_csv(self.db.path)

    def select(self, id: str | list[str] | None = None, discord: str | list[str] | None = None, name: str | list[str] | None = None) -> RAOT.Rows:
        if self.db is None:
            return RAOT.Rows([])
        wheres = []
        params = []
        for arg, col in ((id, 'raot_id'), (discord, 'discord_id'), (name, 'name')):
            if arg is None or arg == []:
                continue
            if isinstance(arg, str):
                wheres.append(f'LOWER({col}) = ?')
                params.append(arg.lower())
                continue
            assert isinstance(arg, list), f'RAOT.select: {col} is {type(arg)}'
            wheres.append(f'LOWER({col}) in (SELECT UNNEST(?))')
            params.append(list(map(str.lower, arg)))
        if len(wheres) == 0:
            return RAOT.Rows(
                self.db.conn.execute('SELECT * FROM raot').fetchall()
            )
        return RAOT.Rows(self.db.conn.execute(f"""
                SELECT * FROM raot
                  WHERE {' AND '.join(wheres)}
            """, params).fetchall())

    def fetch(self, rows: RAOT.Rows) -> list[RAOT.Player]:
        expanded = [row for (raot_id, _, _) in rows for row in self.select(id=raot_id)]
        return RAOT.Rows(expanded).to_players()

    def search(self, *args, **kwargs) -> list[RAOT.Player]:
        return self.fetch(self.select(*args, **kwargs))

    @staticmethod
    def parse_list(raot_list: str) -> list[tuple[str, str, str]]:
        players = []
        for line in raot_list.split('\n'):
            name = line.split('"')[1]
            raot_id = str(int(line.split('[')[1].split(']')[0]))
            discord_id = str(int(line.split('[')[2].split(']')[0]))
            players.append((raot_id, discord_id, name))
        return players

    def _insert(self, players: list[tuple[str, str, str]]) -> None:
        assert self.db is not None
        assert players != []
        self.db.conn.execute(
            'CREATE TEMP TABLE staging AS SELECT * FROM raot WHERE 1 = 0')
        self.db.conn.executemany(
            'INSERT INTO staging VALUES (?, ?, ?)', players)
        self.db.conn.execute("""
            INSERT INTO raot SELECT * FROM staging EXCEPT SELECT * FROM raot
                """)

    def add_list(self, raot_list: str, update: bool = True) -> list[RAOT.Player]:
        if self.db is None:
            return []
        players = RAOT.parse_list(raot_list)
        if players != [] and update:
            self._insert(players)
            self.save()
        return self.select(id=[raot_id for (raot_id, _, _) in players])

    @staticmethod
    def str_of_players(players: list[RAOT.Player]) -> str:
        if players == []:
            return 'No results'
        sep = '\n============================================================\n'
        return sep.join(map(lambda player:
                            f'- {player.names[-1]} ({player.raot_id})\n{", ".join(player.names[::-1])}',
                            players))

    async def query_and_send(self, ctx, method, *args, **kwargs):
        players = method(*args, **kwargs)
        msg = RAOT.str_of_players(players)
        await self.app.buffer_send(ctx, msg)

    @command(help='Search a RAOT player by their ID')
    async def id(self, ctx, raot_id) -> None:
        await self.query_and_send(ctx, self.select, id=raot_id)

    @command(help='Search a RAOT player by their name')
    async def name(self, ctx, name) -> None:
        await self.query_and_send(ctx, self.search, name=name)

    @command(help='Check the DB for matches in an entire lobby from RAOT\'s list command')
    async def list(self, ctx, raot_list) -> None:
        await self.query_and_send(ctx, self.add_list, raot_list)

    @command(help='Get the raw CSV data for the RAOT database')
    async def dump(self, ctx) -> None:
        if self.db is None:
            await ctx.send('No RAOT data')
            return
        await ctx.send(file=discord.File(self.db.path))
