import discord
from discord.ext import commands
from discord.ui import Button, View, Select, Modal, TextInput
import json
import os
from datetime import datetime
import asyncio

# ================= CONFIG =================
intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.guilds = True

bot = commands.Bot(command_prefix='.', intents=intents)

CONFIG_FILE = 'config.json'
PRODUTOS_FILE = 'produtos.json'
# =========================================


# ================= UTIL ===================
def load_json(file, default):
    if os.path.exists(file):
        with open(file, 'r', encoding='utf-8') as f:
            return json.load(f)
    return default


def save_json(file, data):
    with open(file, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=4, ensure_ascii=False)


config = load_json(CONFIG_FILE, {
    'categoria_id': None,
    'logs_privado_id': None,
    'feedback_channel_id': None,
    'pix_info': 'Use .ConfigPix para configurar o PIX',
    'contador_carrinhos': {}
})

produtos = load_json(PRODUTOS_FILE, {})
# =========================================


# ===== CHECK: ADMIN OU DONO ===============
def is_admin_or_owner():
    async def predicate(ctx):
        if not ctx.guild:
            return False

        if ctx.author.id == ctx.guild.owner_id:
            return True

        if ctx.author.guild_permissions.administrator:
            return True

        return False

    return commands.check(predicate)
# =========================================


@bot.event
async def on_ready():
    print(f"🤖 Bot conectado como {bot.user}")
    print("🎯 Pronto para vendas!")
    await bot.change_presence(
        activity=discord.Activity(
            type=discord.ActivityType.watching,
            name="vendas | .ajuda"
        )
    )


# ================= AJUDA ==================
@bot.command(name='ajuda')
@is_admin_or_owner()
async def ajuda(ctx):
    embed = discord.Embed(
        title="📋 Comandos do Bot de Vendas",
        color=discord.Color.blue()
    )

    cmds = [
        (".ConfigCategoria", "Define a categoria dos carrinhos"),
        (".CriarProduto", "Criar um novo produto"),
        (".EnviarPainel", "Enviar painel de compra"),
        (".ListarProdutos", "Listar produtos"),
        (".LogsPrivado #canal", "Configurar logs"),
        (".ConfigFeedback #canal", "Canal de feedback"),
        (".ConfigPix", "Configurar PIX"),
        (".FeedbackCliente", "Solicitar feedback"),
    ]

    for nome, desc in cmds:
        embed.add_field(name=nome, value=desc, inline=False)

    await ctx.send(embed=embed)
# =========================================


# ============== CATEGORIA =================
@bot.command(name='ConfigCategoria')
@is_admin_or_owner()
async def config_categoria(ctx):
    options = [
        discord.SelectOption(label=cat.name, value=str(cat.id))
        for cat in ctx.guild.categories[:25]
    ]

    select = Select(placeholder="Selecione a categoria", options=options)

    async def callback(interaction):
        config['categoria_id'] = int(select.values[0])
        save_json(CONFIG_FILE, config)
        await interaction.response.send_message("✅ Categoria configurada!", ephemeral=True)

    select.callback = callback
    view = View()
    view.add_item(select)

    await ctx.send("⚙️ Escolha a categoria:", view=view)
# =========================================


# ============== PRODUTO ===================
class CriarProdutoModal(Modal):
    def __init__(self):
        super().__init__(title="Criar Produto")

        self.titulo = TextInput(label="Título")
        self.descricao = TextInput(label="Descrição", style=discord.TextStyle.paragraph)
        self.preco = TextInput(label="Preço")
        self.imagem = TextInput(label="Imagem/GIF (URL)", required=False)

        for item in (self.titulo, self.descricao, self.preco, self.imagem):
            self.add_item(item)

    async def on_submit(self, interaction):
        pid = f"prod_{len(produtos)+1}"
        produtos[pid] = {
            "titulo": self.titulo.value,
            "descricao": self.descricao.value,
            "preco": self.preco.value,
            "imagem": self.imagem.value
        }
        save_json(PRODUTOS_FILE, produtos)
        await interaction.response.send_message("✅ Produto criado!", ephemeral=True)


@bot.command(name='CriarProduto')
@is_admin_or_owner()
async def criar_produto(ctx):
    btn = Button(label="➕ Criar Produto", style=discord.ButtonStyle.success)

    async def cb(interaction):
        await interaction.response.send_modal(CriarProdutoModal())

    btn.callback = cb
    view = View()
    view.add_item(btn)

    await ctx.send("Clique para criar um produto:", view=view)
# =========================================


# ============== LISTAR ====================
@bot.command(name='ListarProdutos')
@is_admin_or_owner()
async def listar_produtos(ctx):
    if not produtos:
        await ctx.send("❌ Nenhum produto cadastrado.")
        return

    embed = discord.Embed(title="📦 Produtos", color=discord.Color.blue())
    for k, v in produtos.items():
        embed.add_field(
            name=f"{v['titulo']} ({k})",
            value=f"💰 R$ {v['preco']}",
            inline=False
        )
    await ctx.send(embed=embed)
# =========================================


# ============== PAINEL ====================
@bot.command(name='EnviarPainel')
@is_admin_or_owner()
async def enviar_painel(ctx):
    options = [
        discord.SelectOption(label=v['titulo'], value=k)
        for k, v in produtos.items()
    ]

    select = Select(placeholder="Escolha o produto", options=options[:25])

    async def cb(interaction):
        p = produtos[select.values[0]]

        embed = discord.Embed(
            title=p['titulo'],
            description=p['descricao'],
            color=discord.Color.gold()
        )
        embed.add_field(name="💰 Preço", value=f"R$ {p['preco']}")

        if p['imagem']:
            embed.set_image(url=p['imagem'])

        btn = Button(label="🛒 Comprar", style=discord.ButtonStyle.success)

        async def comprar(i):
            await criar_carrinho(i, p)

        btn.callback = comprar
        v = View(timeout=None)
        v.add_item(btn)

        await interaction.channel.send(embed=embed, view=v)
        await interaction.response.send_message("✅ Painel enviado!", ephemeral=True)

    select.callback = cb
    view = View()
    view.add_item(select)

    await ctx.send("Selecione o produto:", view=view)
# =========================================


# ============== CARRINHO ==================
async def criar_carrinho(interaction, produto):
    guild = interaction.guild
    user = interaction.user

    categoria = guild.get_channel(config['categoria_id'])
    if not categoria:
        await interaction.response.send_message("❌ Categoria não configurada.", ephemeral=True)
        return

    canal = await categoria.create_text_channel(f"🚀{user.name}")

    embed = discord.Embed(
        title=f"🛒 Carrinho - {produto['titulo']}",
        description=produto['descricao'],
        color=discord.Color.blue()
    )
    embed.add_field(name="💰 Valor", value=f"R$ {produto['preco']}")
    embed.add_field(name="📱 PIX", value=config['pix_info'], inline=False)

    aprovar = Button(label="✅ Aprovar", style=discord.ButtonStyle.success)

    async def aprovar_cb(i):
        if i.user.id != guild.owner_id and not i.user.guild_permissions.administrator:
            await i.response.send_message("❌ Sem permissão.", ephemeral=True)
            return
        await i.response.send_message("✅ Pagamento aprovado!")

    aprovar.callback = aprovar_cb
    view = View(timeout=None)
    view.add_item(aprovar)

    await canal.send(user.mention, embed=embed, view=view)
    await interaction.response.send_message(f"Carrinho criado: {canal.mention}", ephemeral=True)
# =========================================


TOKEN = os.getenv("DISCORD_TOKEN")

if __name__ == "__main__":
    print("🚀 Iniciando bot de vendas...")
    bot.run(TOKEN)
