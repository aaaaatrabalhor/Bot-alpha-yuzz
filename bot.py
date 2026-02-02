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
        try:
            with open(file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return default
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
            await ctx.send("❌ Este comando só pode ser usado em servidores.")
            return False

        if ctx.author.id == ctx.guild.owner_id:
            return True

        if ctx.author.guild_permissions.administrator:
            return True

        await ctx.send("❌ Você precisa ser administrador ou dono do servidor.")
        return False

    return commands.check(predicate)
# =========================================


@bot.event
async def on_ready():
    print(f"🤖 Bot conectado como {bot.user}")
    print("🎯 Pronto para vendas!")
    try:
        await bot.change_presence(
            activity=discord.Activity(
                type=discord.ActivityType.watching,
                name="vendas | .ajuda"
            )
        )
    except Exception as e:
        print(f"Erro ao definir presença: {e}")


@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandNotFound):
        await ctx.send("❌ Comando não encontrado. Use `.ajuda` para ver os comandos disponíveis.")
    elif isinstance(error, commands.CheckFailure):
        # Já enviamos mensagem no check
        pass
    else:
        await ctx.send(f"❌ Erro: {str(error)}")
        print(f"Erro no comando {ctx.command}: {error}")


# ================= AJUDA ==================
@bot.command(name='ajuda')
async def ajuda(ctx):
    embed = discord.Embed(
        title="📋 Comandos do Bot de Vendas",
        description="Lista de comandos disponíveis (apenas admins/dono)",
        color=discord.Color.blue()
    )

    cmds = [
        ("`.ConfigCategoria`", "Define a categoria dos carrinhos"),
        ("`.CriarProduto`", "Criar um novo produto"),
        ("`.EnviarPainel`", "Enviar painel de compra"),
        ("`.ListarProdutos`", "Listar produtos cadastrados"),
        ("`.LogsPrivado #canal`", "Configurar canal de logs"),
        ("`.ConfigFeedback #canal`", "Configurar canal de feedback"),
        ("`.ConfigPix`", "Configurar informações do PIX"),
        ("`.RemoverProduto`", "Remover um produto"),
    ]

    for nome, desc in cmds:
        embed.add_field(name=nome, value=desc, inline=False)

    embed.set_footer(text="💡 Comandos disponíveis apenas para administradores")
    await ctx.send(embed=embed)
# =========================================


# ============== CATEGORIA =================
@bot.command(name='ConfigCategoria')
@is_admin_or_owner()
async def config_categoria(ctx):
    if not ctx.guild.categories:
        await ctx.send("❌ Nenhuma categoria encontrada no servidor.")
        return

    options = [
        discord.SelectOption(label=cat.name, value=str(cat.id))
        for cat in ctx.guild.categories[:25]
    ]

    select = Select(placeholder="Selecione a categoria para os carrinhos", options=options)

    async def callback(interaction):
        if interaction.user.id != ctx.author.id:
            await interaction.response.send_message("❌ Apenas quem executou o comando pode selecionar!", ephemeral=True)
            return
        
        config['categoria_id'] = int(select.values[0])
        save_json(CONFIG_FILE, config)
        
        cat_name = ctx.guild.get_channel(int(select.values[0])).name
        await interaction.response.send_message(f"✅ Categoria **{cat_name}** configurada com sucesso!", ephemeral=True)

    select.callback = callback
    view = View(timeout=60)
    view.add_item(select)

    await ctx.send("⚙️ Escolha a categoria onde os carrinhos serão criados:", view=view)
# =========================================


# ============== CONFIG PIX ================
@bot.command(name='ConfigPix')
@is_admin_or_owner()
async def config_pix(ctx):
    class PixModal(Modal):
        def __init__(self):
            super().__init__(title="Configurar PIX")
            
            self.pix_input = TextInput(
                label="Informações do PIX",
                style=discord.TextStyle.paragraph,
                placeholder="Digite a chave PIX ou QR Code...",
                max_length=500
            )
            self.add_item(self.pix_input)
        
        async def on_submit(self, interaction):
            config['pix_info'] = self.pix_input.value
            save_json(CONFIG_FILE, config)
            await interaction.response.send_message("✅ Informações do PIX atualizadas!", ephemeral=True)
    
    btn = Button(label="⚙️ Configurar PIX", style=discord.ButtonStyle.primary)
    
    async def cb(interaction):
        if interaction.user.id != ctx.author.id:
            await interaction.response.send_message("❌ Apenas quem executou o comando pode configurar!", ephemeral=True)
            return
        await interaction.response.send_modal(PixModal())
    
    btn.callback = cb
    view = View(timeout=60)
    view.add_item(btn)
    
    await ctx.send("Clique para configurar as informações do PIX:", view=view)
# =========================================


# ============== LOGS =====================
@bot.command(name='LogsPrivado')
@is_admin_or_owner()
async def logs_privado(ctx, canal: discord.TextChannel = None):
    if not canal:
        await ctx.send("❌ Mencione um canal! Exemplo: `.LogsPrivado #logs`")
        return
    
    config['logs_privado_id'] = canal.id
    save_json(CONFIG_FILE, config)
    await ctx.send(f"✅ Canal de logs configurado: {canal.mention}")
# =========================================


# ============== FEEDBACK =================
@bot.command(name='ConfigFeedback')
@is_admin_or_owner()
async def config_feedback(ctx, canal: discord.TextChannel = None):
    if not canal:
        await ctx.send("❌ Mencione um canal! Exemplo: `.ConfigFeedback #feedback`")
        return
    
    config['feedback_channel_id'] = canal.id
    save_json(CONFIG_FILE, config)
    await ctx.send(f"✅ Canal de feedback configurado: {canal.mention}")
# =========================================


# ============== PRODUTO ===================
class CriarProdutoModal(Modal):
    def __init__(self):
        super().__init__(title="Criar Produto")

        self.titulo = TextInput(
            label="Título do Produto",
            placeholder="Ex: VIP Discord",
            max_length=100
        )
        self.descricao = TextInput(
            label="Descrição",
            style=discord.TextStyle.paragraph,
            placeholder="Descreva o produto...",
            max_length=1000
        )
        self.preco = TextInput(
            label="Preço (apenas números)",
            placeholder="Ex: 19.90",
            max_length=20
        )
        self.imagem = TextInput(
            label="URL da Imagem (opcional)",
            placeholder="https://exemplo.com/imagem.png",
            required=False,
            max_length=500
        )

        for item in (self.titulo, self.descricao, self.preco, self.imagem):
            self.add_item(item)

    async def on_submit(self, interaction):
        pid = f"prod_{len(produtos)+1}"
        produtos[pid] = {
            "titulo": self.titulo.value,
            "descricao": self.descricao.value,
            "preco": self.preco.value,
            "imagem": self.imagem.value if self.imagem.value else ""
        }
        save_json(PRODUTOS_FILE, produtos)
        
        embed = discord.Embed(
            title="✅ Produto Criado!",
            description=f"**{self.titulo.value}** foi adicionado ao catálogo.",
            color=discord.Color.green()
        )
        embed.add_field(name="ID", value=pid)
        embed.add_field(name="Preço", value=f"R$ {self.preco.value}")
        
        await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.command(name='CriarProduto')
@is_admin_or_owner()
async def criar_produto(ctx):
    btn = Button(label="➕ Criar Novo Produto", style=discord.ButtonStyle.success)

    async def cb(interaction):
        if interaction.user.id != ctx.author.id:
            await interaction.response.send_message("❌ Apenas quem executou o comando pode criar!", ephemeral=True)
            return
        await interaction.response.send_modal(CriarProdutoModal())

    btn.callback = cb
    view = View(timeout=60)
    view.add_item(btn)

    await ctx.send("📦 Clique no botão para criar um novo produto:", view=view)
# =========================================


# ============== LISTAR ====================
@bot.command(name='ListarProdutos')
@is_admin_or_owner()
async def listar_produtos(ctx):
    if not produtos:
        await ctx.send("❌ Nenhum produto cadastrado. Use `.CriarProduto` para adicionar.")
        return

    embed = discord.Embed(
        title="📦 Produtos Cadastrados",
        description="Lista de todos os produtos disponíveis",
        color=discord.Color.blue()
    )
    
    for k, v in produtos.items():
        embed.add_field(
            name=f"🏷️ {v['titulo']}",
            value=f"💰 R$ {v['preco']}\n🆔 `{k}`",
            inline=False
        )
    
    embed.set_footer(text=f"Total: {len(produtos)} produto(s)")
    await ctx.send(embed=embed)
# =========================================


# ============== REMOVER PRODUTO ===========
@bot.command(name='RemoverProduto')
@is_admin_or_owner()
async def remover_produto(ctx):
    if not produtos:
        await ctx.send("❌ Nenhum produto para remover.")
        return

    options = [
        discord.SelectOption(label=v['titulo'], value=k, description=f"R$ {v['preco']}")
        for k, v in list(produtos.items())[:25]
    ]

    select = Select(placeholder="Selecione o produto para remover", options=options)

    async def cb(interaction):
        if interaction.user.id != ctx.author.id:
            await interaction.response.send_message("❌ Apenas quem executou o comando pode remover!", ephemeral=True)
            return
        
        produto_id = select.values[0]
        produto_nome = produtos[produto_id]['titulo']
        del produtos[produto_id]
        save_json(PRODUTOS_FILE, produtos)
        
        await interaction.response.send_message(f"✅ Produto **{produto_nome}** removido!", ephemeral=True)

    select.callback = cb
    view = View(timeout=60)
    view.add_item(select)

    await ctx.send("🗑️ Selecione o produto para remover:", view=view)
# =========================================


# ============== PAINEL ====================
@bot.command(name='EnviarPainel')
@is_admin_or_owner()
async def enviar_painel(ctx):
    if not produtos:
        await ctx.send("❌ Nenhum produto cadastrado. Use `.CriarProduto` primeiro.")
        return

    options = [
        discord.SelectOption(
            label=v['titulo'],
            value=k,
            description=f"R$ {v['preco']}"
        )
        for k, v in list(produtos.items())[:25]
    ]

    select = Select(placeholder="Escolha o produto para enviar", options=options)

    async def cb(interaction):
        if interaction.user.id != ctx.author.id:
            await interaction.response.send_message("❌ Apenas quem executou o comando pode selecionar!", ephemeral=True)
            return
            
        produto_id = select.values[0]
        p = produtos[produto_id]

        embed = discord.Embed(
            title=f"🛒 {p['titulo']}",
            description=p['descricao'],
            color=discord.Color.gold()
        )
        embed.add_field(name="💰 Preço", value=f"R$ {p['preco']}", inline=False)

        if p.get('imagem'):
            embed.set_image(url=p['imagem'])

        embed.set_footer(text="Clique no botão abaixo para comprar!")

        btn = Button(label="🛒 Comprar Agora", style=discord.ButtonStyle.success, custom_id=f"comprar_{produto_id}")

        async def comprar(i):
            await criar_carrinho(i, p, produto_id)

        btn.callback = comprar
        v = View(timeout=None)
        v.add_item(btn)

        await interaction.channel.send(embed=embed, view=v)
        await interaction.response.send_message("✅ Painel enviado com sucesso!", ephemeral=True)

    select.callback = cb
    view = View(timeout=60)
    view.add_item(select)

    await ctx.send("📋 Selecione qual produto deseja enviar:", view=view)
# =========================================


# ============== CARRINHO ==================
async def criar_carrinho(interaction, produto, produto_id):
    guild = interaction.guild
    user = interaction.user

    if not config.get('categoria_id'):
        await interaction.response.send_message("❌ Categoria não configurada. Peça ao administrador usar `.ConfigCategoria`", ephemeral=True)
        return

    categoria = guild.get_channel(config['categoria_id'])
    if not categoria:
        await interaction.response.send_message("❌ Categoria não encontrada. Configure novamente com `.ConfigCategoria`", ephemeral=True)
        return

    try:
        # Criar canal do carrinho
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(read_messages=False),
            user: discord.PermissionOverwrite(read_messages=True, send_messages=True),
            guild.me: discord.PermissionOverwrite(read_messages=True, send_messages=True)
        }
        
        canal = await categoria.create_text_channel(
            name=f"🛒┃{user.name}",
            overwrites=overwrites
        )

        # Embed do carrinho
        embed = discord.Embed(
            title=f"🛒 Carrinho de Compra",
            description=f"**Produto:** {produto['titulo']}\n{produto['descricao']}",
            color=discord.Color.blue()
        )
        embed.add_field(name="💰 Valor Total", value=f"R$ {produto['preco']}", inline=False)
        embed.add_field(name="📱 Informações de Pagamento", value=config['pix_info'], inline=False)
        embed.add_field(
            name="📋 Instruções",
            value="1️⃣ Realize o pagamento\n2️⃣ Envie o comprovante aqui\n3️⃣ Aguarde aprovação",
            inline=False
        )
        
        if produto.get('imagem'):
            embed.set_thumbnail(url=produto['imagem'])
        
        embed.set_footer(text=f"Comprador: {user.name}", icon_url=user.display_avatar.url)

        # Botões
        aprovar = Button(label="✅ Aprovar Pagamento", style=discord.ButtonStyle.success)
        fechar = Button(label="🔒 Fechar Carrinho", style=discord.ButtonStyle.danger)

        async def aprovar_cb(i):
            if i.user.id != guild.owner_id and not i.user.guild_permissions.administrator:
                await i.response.send_message("❌ Apenas administradores podem aprovar pagamentos.", ephemeral=True)
                return
            
            embed_aprovado = discord.Embed(
                title="✅ Pagamento Aprovado!",
                description=f"Obrigado pela compra, {user.mention}!",
                color=discord.Color.green()
            )
            await i.response.send_message(embed=embed_aprovado)
            
            # Log
            if config.get('logs_privado_id'):
                log_channel = guild.get_channel(config['logs_privado_id'])
                if log_channel:
                    log_embed = discord.Embed(
                        title="💰 Venda Aprovada",
                        color=discord.Color.green()
                    )
                    log_embed.add_field(name="Cliente", value=user.mention)
                    log_embed.add_field(name="Produto", value=produto['titulo'])
                    log_embed.add_field(name="Valor", value=f"R$ {produto['preco']}")
                    log_embed.add_field(name="Aprovado por", value=i.user.mention)
                    log_embed.timestamp = datetime.now()
                    await log_channel.send(embed=log_embed)

        async def fechar_cb(i):
            if i.user.id != guild.owner_id and not i.user.guild_permissions.administrator and i.user.id != user.id:
                await i.response.send_message("❌ Apenas administradores ou o comprador podem fechar.", ephemeral=True)
                return
            
            await i.response.send_message("🔒 Fechando carrinho em 5 segundos...")
            await asyncio.sleep(5)
            await canal.delete()

        aprovar.callback = aprovar_cb
        fechar.callback = fechar_cb
        
        view = View(timeout=None)
        view.add_item(aprovar)
        view.add_item(fechar)

        await canal.send(f"👋 Olá {user.mention}! Bem-vindo ao seu carrinho de compras.", embed=embed, view=view)
        await interaction.response.send_message(f"✅ Carrinho criado: {canal.mention}", ephemeral=True)

    except discord.Forbidden:
        await interaction.response.send_message("❌ Não tenho permissão para criar canais!", ephemeral=True)
    except Exception as e:
        await interaction.response.send_message(f"❌ Erro ao criar carrinho: {str(e)}", ephemeral=True)
        print(f"Erro ao criar carrinho: {e}")
# =========================================


# ================= INICIAR ================
TOKEN = os.getenv("DISCORD_TOKEN")

if __name__ == "__main__":
    if not TOKEN:
        print("❌ ERRO: Token do Discord não encontrado!")
        print("💡 Configure a variável de ambiente DISCORD_TOKEN")
    else:
        print("🚀 Iniciando bot de vendas...")
        try:
            bot.run(TOKEN)
        except Exception as e:
            print(f"❌ Erro ao iniciar bot: {e}")
# =========================================
