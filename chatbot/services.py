import json
import re
from decimal import Decimal
from groq import Groq
from products.models import Product
from asgiref.sync import sync_to_async
from fuzzywuzzy import fuzz, process
import aiohttp
import math


class DecimalEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super().default(obj)


class ChatbotService:
    
    def __init__(self, groq_api_key: str):
        self.ai = Groq(api_key=groq_api_key)
        self.encoder = DecimalEncoder()
        
        # Dados da farmácia
        self.pharmacy_cep = "14097020"
        self.pharmacy_city = "Ribeirão Preto"
        self.pharmacy_state = "SP"
        self.pharmacy_address = "Rua das Flores, 123 - Centro, São Carlos - SP"
        self.phone = "(16) 99297-4306"
        self.payment_methods = ["PIX", "Cartão de crédito", "Cartão de débito", "Dinheiro"]
        self.pix_key = "farmacia@exemplo.com"
        
        # Configurações de entrega
        self.delivery_info = {
            "tempo_centro": "15 minutos",
            "tempo_bairros": "15 - 45 minutos",
            "taxa_gratis_acima": 50.00,
            "taxa_valor": 10.00,
            "horarios": "Segunda a Sábado: 9h às 19h"
        }
    
    async def process_message(self, message: str, user_id: str = "default") -> dict:
        try:
            # Primeiro verifica se é um callback de botão (vem do Telegram com prefixo)
            if message.startswith("callback:"):
                callback_data = message.replace("callback:", "").strip()
                return await self.handle_callback(callback_data, user_id)
            
            # Se a mensagem é um dos callbacks diretos (sem prefixo)
            if message in ["localizacao", "pagamento", "entrega", "horario", "buscar", "menu"]:
                return await self.handle_callback(message, user_id)
            
            # Se começa com product_ ou frete_ (callbacks de produtos)
            if message.startswith("product_") or message.startswith("frete_"):
                return await self.handle_callback(message, user_id)
            
            analysis = await self._ai_understand_message(message)
            response = await self._ai_create_response(analysis, message)
            return response
        except Exception as e:
            print(f"Erro: {e}")
            import traceback
            traceback.print_exc()
            return self._emergency_response()
    
    async def handle_callback(self, callback_data: str, user_id: str = "default") -> dict:
        """Lida com callbacks dos botões - método público"""
        
        if callback_data == "localizacao":
            return await self._ai_response_location()
        
        elif callback_data == "pagamento":
            return await self._ai_response_payment()
        
        elif callback_data == "entrega":
            return await self._ai_response_delivery()
        
        elif callback_data == "horario":
            return await self._ai_response_schedule()
        
        elif callback_data == "buscar":
            return {
                "text": "🔍 **Digite o nome do medicamento ou produto que procura:**\n\nExemplos: dipirona, paracetamol, amoxicilina...\n\n📱 " + self.phone,
                "buttons": [
                    {"text": "💬 WhatsApp", "url": f"https://wa.me/55{self.phone.replace('(', '').replace(')', '').replace(' ', '').replace('-', '')}"},
                    {"text": "📍 Localização", "callback_data": "localizacao"},
                    {"text": "🏠 Menu", "callback_data": "menu"}
                ]
            }
        
        elif callback_data.startswith("product_"):
            product_id = int(callback_data.replace("product_", ""))
            return await self._get_product_by_id(product_id)
        
        elif callback_data.startswith("frete_"):
            # Remove o prefixo frete_ e mostra mensagem pedindo CEP
            product_part = callback_data.replace("frete_", "")
            return {
                "text": f"🚚 **Para calcular o frete, informe seu CEP aqui no chat:**\n\n📦 Digite apenas os números, exemplo: 14097020\n\nOu envie seu CEP com formato: 14097-020\n\n📱 {self.phone}",
                "buttons": [
                    {"text": "💬 WhatsApp", "url": f"https://wa.me/55{self.phone.replace('(', '').replace(')', '').replace(' ', '').replace('-', '')}"},
                    {"text": "📍 Localização", "callback_data": "localizacao"},
                    {"text": "🔍 Buscar produto", "callback_data": "buscar"}
                ]
            }
        
        elif callback_data == "menu":
            return await self._ai_response_greeting("menu")
        
        else:
            return await self._ai_response_general("callback não reconhecido")
    
    async def _get_product_by_id(self, product_id: int) -> dict:
        """Busca produto por ID e formata resposta"""
        all_products = await self._get_all_products()
        product = next((p for p in all_products if p['id'] == product_id), None)
        
        if not product:
            return {
                "text": f"❌ **Produto não encontrado.**\n\n📱 {self.phone}",
                "buttons": [
                    {"text": "💬 WhatsApp", "url": f"https://wa.me/55{self.phone.replace('(', '').replace(')', '').replace(' ', '').replace('-', '')}"},
                    {"text": "🔍 Buscar produto", "callback_data": "buscar"}
                ]
            }
        
        stock_emoji = "✅" if product['stock'] > 0 else "❌"
        stock_text = f"📦 {product['stock']} unidades em estoque" if product['stock'] > 0 else "❌ Fora de estoque"
        
        text = f"""✅ **{product['name']}**

📝 {product['description']}

💰 **Preço:** R$ {product['price']:.2f}
{stock_text}

{'🛒 Disponível para compra!' if product['stock'] > 0 else '📞 Consulte disponibilidade'}

📱 {self.phone}"""
        
        buttons = [
            {"text": "💬 Comprar via WhatsApp", "url": f"https://wa.me/55{self.phone.replace('(', '').replace(')', '').replace(' ', '').replace('-', '')}?text=Quero comprar {product['name']}"},
            {"text": "🚚 Calcular frete", "callback_data": f"frete_{product['id']}"},
            {"text": "🔍 Buscar outro", "callback_data": "buscar"}
        ]
        
        return {"text": text, "buttons": buttons}
    
    async def _ai_understand_message(self, message: str) -> dict:
        """Análise inteligente da mensagem com detecção de erros ortográficos"""
        
        # Primeiro, verifica se há CEP na mensagem (isso é útil independente da IA)
        cep_pattern = r'\b\d{5}[-]?\d{3}\b'
        cep_match = re.search(cep_pattern, message)
        cep_encontrado = cep_match.group(0) if cep_match else None
        
        # Busca contexto dos produtos
        products_context = await self._get_products_context()
        
        prompt = f"""Você é uma IA que entende mensagens de clientes de farmácia.

MENSAGEM DO CLIENTE:
"{message}"

CONTEXTO - PRODUTOS DISPONÍVEIS:
{products_context}

SUA TAREFA:
Analise a mensagem usando inteligência natural e compreensão humana.

O que o cliente quer?
- Está procurando um produto específico? (tem dipirona, quero paracetamol)
- Está descrevendo um problema/sintoma? (estou com dor de cabeça, meu intestino está preso)
- Está perguntando sobre localização? (onde fica, qual endereço)
- Está perguntando sobre pagamento? (aceita pix, como pago)
- Está perguntando sobre entrega? (faz entrega, qual o frete)
- Está perguntando sobre horário? (que horas abre, está aberto)
- É uma saudação ou conversa casual? (oi, olá, bom dia)
- É outra coisa?

O cliente escreveu algo errado? (diperona ao invés de dipirona, amoxilina ao invés de amoxicilina, deperona ao invés de dipirona)
Se sim, qual o nome correto? Se não, retorne null.

DICA: Se o cliente escreveu "tem amoxilina?", ele quer dizer "Amoxicilina".
Se escreveu "tem deperona?", ele quer dizer "Dipirona".
Se escreveu "tem diperona?", ele quer dizer "Dipirona".

Há um CEP na mensagem? {"Sim, CEP: " + cep_encontrado if cep_encontrado else "Não"}

Se o cliente enviou um CEP (apenas números ou com hífen), ele quer calcular o frete!

Retorne JSON:
{{
  "intencao_principal": "produto|sintoma|localizacao|pagamento|entrega|horario|saudacao|outro",
  "detalhes": {{
    "produto_mencionado": "nome do produto que ele quis dizer ou null",
    "sintoma_descrito": "sintoma ou null",
    "cep_encontrado": {"CEP encontrado" if cep_encontrado else "null"},
    "tem_erro_escrita": true|false,
    "sugestao_correcao": "texto correto se houver erro ou null"
  }},
  "contexto_adicional": "qualquer informação relevante"
}}"""

        try:
            response = self.ai.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,  # Temperatura mais baixa para respostas mais consistentes
                max_tokens=400
            )
            
            result = response.choices[0].message.content.strip()
            result = result.replace('```json', '').replace('```', '').strip()
            json_match = re.search(r'\{.*\}', result, re.DOTALL)
            
            if json_match:
                data = json.loads(json_match.group(0))
                
                # Garante que o CEP seja incluído se encontrado
                if cep_encontrado:
                    data['detalhes']['cep_encontrado'] = cep_encontrado
                    # Se tem CEP, prioriza entrega (mesmo que a IA tenha dito outra coisa)
                    data['intencao_principal'] = 'entrega'
                
                return data
            else:
                raise Exception("JSON não encontrado")
                
        except Exception as e:
            print(f"Erro análise IA: {e}")
            return await self._ai_emergency_analysis(message, cep_encontrado)
    
    async def _ai_emergency_analysis(self, message: str, cep_encontrado: str = None) -> dict:
        """Análise de emergência - apenas para CEP, o resto é 'outro'"""
        
        return {
            "intencao_principal": "entrega" if cep_encontrado else "outro",
            "detalhes": {
                "produto_mencionado": None,
                "sintoma_descrito": None,
                "cep_encontrado": cep_encontrado,
                "tem_erro_escrita": False,
                "sugestao_correcao": None
            },
            "contexto_adicional": ""
        }
    
    async def _ai_create_response(self, analysis: dict, original_message: str) -> dict:
        intencao = analysis.get('intencao_principal', 'outro')
        detalhes = analysis.get('detalhes', {})
        
        if intencao == 'saudacao':
            return await self._ai_response_greeting(original_message)
        
        elif intencao == 'produto':
            produto = detalhes.get('produto_mencionado')
            return await self._ai_response_product(produto, original_message, detalhes)
        
        elif intencao == 'sintoma':
            sintoma = detalhes.get('sintoma_descrito')
            return await self._ai_response_symptom(sintoma, original_message)
        
        elif intencao == 'localizacao':
            return await self._ai_response_location()
        
        elif intencao == 'pagamento':
            return await self._ai_response_payment()
        
        elif intencao == 'entrega':
            cep = detalhes.get('cep_encontrado')
            if cep:
                cep_clean = re.sub(r'\D', '', cep)
                if len(cep_clean) == 8:
                    return await self._calculate_delivery_fee(cep_clean)
            return await self._ai_response_delivery()
        
        elif intencao == 'horario':
            return await self._ai_response_schedule()
        
        else:
            return await self._ai_response_general(original_message)
    
    async def _ai_response_greeting(self, message: str) -> dict:
        text = f"""👋 **Olá! Sou o assistente da Farmácia!**

Posso ajudar com:
• 🔍 Busca de medicamentos
• 📍 Localização e horários
• 💳 Formas de pagamento
• 🚚 Informações sobre entrega

É só me perguntar! 😊

📱 {self.phone}"""
        
        buttons = [
            {"text": "💬 WhatsApp", "url": f"https://wa.me/55{self.phone.replace('(', '').replace(')', '').replace(' ', '').replace('-', '')}"},
            {"text": "🔍 Buscar produto", "callback_data": "buscar"},
            {"text": "📍 Localização", "callback_data": "localizacao"},
            {"text": "🚚 Calcular frete", "callback_data": "entrega"}
        ]
        
        return {"text": text, "buttons": buttons}
    
    async def _ai_response_product(self, produto_nome: str, original_message: str, detalhes: dict) -> dict:
        if not produto_nome:
            return await self._ai_response_general(original_message)
        
        all_products = await self._get_all_products()
        
        if not all_products:
            return {
                "text": f"""❌ **Nenhum produto disponível no momento.**

📱 Entre em contato:
{self.phone}""",
                "buttons": [
                    {"text": "💬 WhatsApp", "url": f"https://wa.me/55{self.phone.replace('(', '').replace(')', '').replace(' ', '').replace('-', '')}"}
                ]
            }
        
        # Busca produtos com fuzzy matching
        matching_products = await self._ai_find_matching_products(produto_nome, all_products)
        
        # Se não encontrou nada, busca por partes do nome
        if not matching_products:
            # Tenta encontrar por partes da palavra
            for product in all_products:
                if produto_nome.lower() in product['name'].lower():
                    matching_products = [product]
                    break
        
        if not matching_products:
            # Sugere os 3 produtos mais similares como botões
            return await self._suggest_similar_products_as_buttons(produto_nome, all_products)
        
        if len(matching_products) == 1:
            # Se tem erro de escrita, formata com correção
            if detalhes.get('tem_erro_escrita') and detalhes.get('sugestao_correcao'):
                return await self._format_single_product_with_correction(matching_products[0], detalhes)
            else:
                return await self._ai_format_single_product_response(matching_products[0])
        
        # Se encontrou múltiplos produtos, mostra os 3 primeiros como opções
        return await self._show_top_3_products_as_buttons(matching_products, produto_nome)
    
    async def _ai_find_matching_products(self, produto_nome: str, all_products: list) -> list:
        product_names = {p['name']: p for p in all_products}
        
        # Tenta primeiro com token sort ratio (melhor para palavras escritas errado)
        matches = process.extract(produto_nome, product_names.keys(), 
                                 scorer=fuzz.token_sort_ratio, limit=10)
        
        # Filtra por um limite mais baixo (50) para capturar erros de escrita
        good_matches = [m for m in matches if m[1] >= 50]
        
        if not good_matches:
            return []
        
        result = []
        for match_name, score in good_matches[:3]:  # Limita a 3 produtos
            result.append(product_names[match_name])
        
        return result
    
    async def _suggest_similar_products_as_buttons(self, produto_buscado: str, all_products: list) -> dict:
        # Pega os 3 primeiros produtos disponíveis
        top_products = all_products[:3]
        
        text = f"""🤔 **Não encontrei '{produto_buscado}'**

💡 **Talvez você esteja procurando por algum destes:**

📱 {self.phone}"""
        
        buttons = []
        
        for product in top_products:
            stock_emoji = "✅" if product['stock'] > 0 else "❌"
            buttons.append({
                "text": f"{product['name']} - R$ {product['price']:.2f} {stock_emoji}",
                "callback_data": f"product_{product['id']}"
            })
        
        # Adiciona botões de ações
        buttons.extend([
            {"text": "💬 WhatsApp", "url": f"https://wa.me/55{self.phone.replace('(', '').replace(')', '').replace(' ', '').replace('-', '')}"},
            {"text": "🔍 Buscar outro", "callback_data": "buscar"}
        ])
        
        return {"text": text, "buttons": buttons}
    
    async def _show_top_3_products_as_buttons(self, products: list, produto_nome: str) -> dict:
        text = f"""🔍 **Encontrei produtos relacionados a '{produto_nome}':**

👆 **Selecione uma opção:**

📱 {self.phone}"""
        
        buttons = []
        
        for product in products[:3]:  # Limita a 3 produtos
            stock_emoji = "✅" if product['stock'] > 0 else "❌"
            buttons.append({
                "text": f"{product['name']} - R$ {product['price']:.2f} {stock_emoji}",
                "callback_data": f"product_{product['id']}"
            })
        
        # Adiciona botões de ações
        buttons.extend([
            {"text": "💬 WhatsApp", "url": f"https://wa.me/55{self.phone.replace('(', '').replace(')', '').replace(' ', '').replace('-', '')}"},
            {"text": "🔍 Buscar outro", "callback_data": "buscar"}
        ])
        
        return {"text": text, "buttons": buttons}
    
    async def _format_single_product_with_correction(self, product: dict, detalhes: dict) -> dict:
        stock_emoji = "✅" if product['stock'] > 0 else "❌"
        stock_text = f"📦 {product['stock']} unidades em estoque" if product['stock'] > 0 else "❌ Fora de estoque"
        
        text = f"""🤔 **Você quis dizer {product['name']}?**

✅ **{product['name']}**

📝 {product['description']}

💰 **Preço:** R$ {product['price']:.2f}
{stock_text}

{'🛒 Disponível para compra!' if product['stock'] > 0 else '📞 Consulte disponibilidade'}

📱 {self.phone}"""
        
        buttons = [
            {"text": "💬 Comprar via WhatsApp", "url": f"https://wa.me/55{self.phone.replace('(', '').replace(')', '').replace(' ', '').replace('-', '')}?text=Quero comprar {product['name']}"},
            {"text": "🚚 Calcular frete", "callback_data": f"frete_{product['id']}"},
            {"text": "🔍 Buscar outro", "callback_data": "buscar"}
        ]
        
        return {"text": text, "buttons": buttons}
    
    async def _ai_format_single_product_response(self, product: dict) -> dict:
        stock_emoji = "✅" if product['stock'] > 0 else "❌"
        stock_text = f"📦 {product['stock']} unidades em estoque" if product['stock'] > 0 else "❌ Fora de estoque"
        
        text = f"""✅ **{product['name']}**

📝 {product['description']}

💰 **Preço:** R$ {product['price']:.2f}
{stock_text}

{'🛒 Disponível para compra!' if product['stock'] > 0 else '📞 Consulte disponibilidade'}

📱 {self.phone}"""
        
        buttons = [
            {"text": "💬 Comprar via WhatsApp", "url": f"https://wa.me/55{self.phone.replace('(', '').replace(')', '').replace(' ', '').replace('-', '')}?text=Quero comprar {product['name']}"},
            {"text": "🚚 Calcular frete", "callback_data": f"frete_{product['id']}"},
            {"text": "🔍 Buscar outro", "callback_data": "buscar"}
        ]
        
        return {"text": text, "buttons": buttons}
    
    async def _ai_response_symptom(self, sintoma: str, original_message: str) -> dict:
        if not sintoma:
            return await self._ai_response_general(original_message)
        
        all_products = await self._get_all_products()
        
        if not all_products:
            return {
                "text": f"""❌ **Nenhum produto disponível.**

📱 Entre em contato:
{self.phone}""",
                "buttons": [
                    {"text": "💬 WhatsApp", "url": f"https://wa.me/55{self.phone.replace('(', '').replace(')', '').replace(' ', '').replace('-', '')}"}
                ]
            }
        
        products_list = [{"id": p['id'], "name": p['name'], "description": p['description']} for p in all_products[:50]]
        
        prompt = f"""Cliente relatou: "{original_message}"
Sintoma/problema identificado: "{sintoma}"

PRODUTOS DISPONÍVEIS:
{json.dumps(products_list, ensure_ascii=False)}

TAREFA FARMACÊUTICA:
Identifique produtos que podem tratar/aliviar este sintoma.

Use conhecimento farmacêutico:
- Dor de cabeça → analgésicos (dipirona, paracetamol, ibuprofeno)
- Intestino preso → laxantes
- Cólica → antiespasmódicos
- Náusea → antieméticos
- Azia → antiácidos

Seja criterioso e lógico.
Máximo 3 produtos mais adequados.

Retorne IDs:
{{"produtos_recomendados": [1, 5, 12]}}

Se não houver produtos adequados: {{"produtos_recomendados": []}}"""

        try:
            response = self.ai.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=200
            )
            
            result = response.choices[0].message.content.strip()
            result = result.replace('```json', '').replace('```', '').strip()
            json_match = re.search(r'\{.*\}', result, re.DOTALL)
            
            if json_match:
                data = json.loads(json_match.group(0))
                ids = data.get('produtos_recomendados', [])
                
                if ids:
                    recommended = [p for p in all_products if p['id'] in ids][:3]
                    
                    if 'ejaculação' in sintoma.lower() or 'precoce' in sintoma.lower():
                        return self._format_ejaculacao_precoce_response(recommended, sintoma)
                    
                    text = f"💊 **Recomendações para {sintoma}:**\n\n"
                    buttons = []
                    
                    for i, product in enumerate(recommended, 1):
                        stock_emoji = "✅" if product['stock'] > 0 else "❌"
                        text += f"**{product['name']}**\n"
                        text += f"📝 {product['description'][:70]}...\n"
                        text += f"💰 R$ {product['price']:.2f} | {stock_emoji}\n\n"
                        
                        buttons.append({
                            "text": f"{product['name']} - R$ {product['price']:.2f}",
                            "callback_data": f"product_{product['id']}"
                        })
                    
                    text += f"📱 {self.phone}"
                    
                    # Adiciona botão de WhatsApp
                    buttons.append({"text": "💬 WhatsApp", "url": f"https://wa.me/55{self.phone.replace('(', '').replace(')', '').replace(' ', '').replace('-', '')}"})
                    
                    return {"text": text, "buttons": buttons}
        
        except Exception as e:
            print(f"Erro recomendação IA: {e}")
        
        return {
            "text": f"""❌ **Não encontrei produtos específicos para {sintoma}**

📝 **É importante consultar um médico antes de iniciar qualquer tratamento.**

💬 **Entre em contato para mais orientações:**
📱 {self.phone}""",
            "buttons": [{"text": "💬 WhatsApp", "url": f"https://wa.me/55{self.phone.replace('(', '').replace(')', '').replace(' ', '').replace('-', '')}"}]
        }
    
    def _format_ejaculacao_precoce_response(self, products: list, sintoma: str) -> dict:
        if not products:
            return {
                "text": f"""💊 **Para {sintoma},**

📝 **É importante consultar um médico para avaliação adequada.**

💬 **Entre em contato para mais informações:**
📱 {self.phone}""",
                "buttons": [{"text": "💬 WhatsApp", "url": f"https://wa.me/55{self.phone.replace('(', '').replace(')', '').replace(' ', '').replace('-', '')}"}]
            }
        
        product = products[0]
        
        text = f"""✅ **{product['name']}**

📝 {product['description']}

💰 **Preço:** R$ {product['price']:.2f}
📦 **Estoque:** {product['stock']} un.

🤔 **Para {sintoma},** podemos oferecer opções como a {product['name']} 🚀

📝 **É importante consultar um médico antes de iniciar qualquer tratamento.**

💬 **Se tiver mais alguma dúvida, basta me perguntar ou enviar um WhatsApp!**

📱 {self.phone}"""
        
        buttons = [
            {"text": "💬 WhatsApp", "url": f"https://wa.me/55{self.phone.replace('(', '').replace(')', '').replace(' ', '').replace('-', '')}"},
            {"text": "🔍 Buscar outros", "callback_data": "buscar"}
        ]
        
        return {"text": text, "buttons": buttons}
    
    async def _ai_response_location(self) -> dict:
        text = f"""📍 **Localização:**

📍 {self.pharmacy_address}
🗺️ **Como chegar:**
• Próximo à Praça Central
• Ao lado do Banco do Brasil
• Estacionamento gratuito

🚗 **Estamos a 5 min do centro!**

📱 {self.phone}"""
        
        buttons = [
            {"text": "💬 WhatsApp", "url": f"https://wa.me/55{self.phone.replace('(', '').replace(')', '').replace(' ', '').replace('-', '')}"},
            {"text": "🚚 Calcular frete", "callback_data": "entrega"},
            {"text": "🔍 Buscar produto", "callback_data": "buscar"}
        ]
        
        return {"text": text, "buttons": buttons}
    
    async def _ai_response_payment(self) -> dict:
        text = f"""💳 **Formas de Pagamento:**

✅ **Aceitamos:**
• 💰 PIX (Chave: {self.pix_key})
• 💳 Cartões (Crédito/Débito todas as bandeiras)
• 💵 Dinheiro

💰 **Condições:**
• À vista: 5% de desconto no PIX
• Parcelamento: Até 12x no cartão
• Delivery: Pode pagar na entrega

📞 **Dúvidas?** 💬 {self.phone}"""
        
        buttons = [
            {"text": "💬 WhatsApp", "url": f"https://wa.me/55{self.phone.replace('(', '').replace(')', '').replace(' ', '').replace('-', '')}"},
            {"text": "🔍 Buscar produto", "callback_data": "buscar"},
            {"text": "📍 Localização", "callback_data": "localizacao"}
        ]
        
        return {"text": text, "buttons": buttons}
    
    async def _ai_response_delivery(self) -> dict:
        text = f"""🚚 **Serviço de Delivery**

🚚 **Entregamos em até {self.delivery_info['tempo_centro']} na região central**

📍 **Área de cobertura:**
• Centro: {self.delivery_info['tempo_centro']}
• Bairros próximos: {self.delivery_info['tempo_bairros']}

💰 **Taxa de entrega:**
• Acima de R$ {self.delivery_info['taxa_gratis_acima']:.2f}: Grátis
• Abaixo de R$ {self.delivery_info['taxa_gratis_acima']:.2f}: R$ {self.delivery_info['taxa_valor']:.2f}

⏰ **Horários:**
{self.delivery_info['horarios']}

💳 **Aceitamos cartões, PIX e dinheiro**

📦 **Para calcular o frete exato, digite seu CEP aqui no chat!**

📱 {self.phone}"""
        
        buttons = [
            {"text": "💬 WhatsApp", "url": f"https://wa.me/55{self.phone.replace('(', '').replace(')', '').replace(' ', '').replace('-', '')}"},
            {"text": "📍 Localização", "callback_data": "localizacao"},
            {"text": "🔍 Buscar produto", "callback_data": "buscar"}
        ]
        
        return {"text": text, "buttons": buttons}
    
    async def _calculate_delivery_fee(self, cep: str) -> dict:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"https://viacep.com.br/ws/{cep}/json/") as response:
                    if response.status == 200:
                        data = await response.json()
                        
                        if data.get('erro'):
                            return self._invalid_cep_response()
                        
                        city = data.get('localidade', '')
                        state = data.get('uf', '')
                        bairro = data.get('bairro', '')
                        
                        # Verifica se está na mesma cidade
                        if city.upper() != self.pharmacy_city.upper():
                            return self._outside_delivery_area(city, state)
                        
                        # Obtém coordenadas do CEP do cliente
                        cliente_coords = await self._get_cep_coordinates(cep)
                        
                        if cliente_coords:
                            # Coordenadas da farmácia (CEP 14097020 - Ribeirão Preto)
                            farmacia_coords = (-21.1704, -47.8103)  # Ribeirão Preto, SP
                            lat1, lon1 = farmacia_coords
                            lat2, lon2 = cliente_coords
                            distance = self._calculate_distance(lat1, lon1, lat2, lon2)
                        else:
                            # Se não conseguir coordenadas, usa valor padrão baseado no bairro
                            distance = self._estimate_distance_by_neighborhood(bairro)
                        
                        # Calcula frete baseado na distância (0-15 reais)
                        if distance <= 3:
                            fee = 0.0
                            msg = "Grátis 🎉"
                        elif distance <= 6:
                            fee = 5.0
                            msg = "R$ 5,00"
                        elif distance <= 10:
                            fee = 10.0
                            msg = "R$ 10,00"
                        else:
                            fee = 15.0
                            msg = "R$ 15,00"
                        
                        text = f"""🚚 **Frete Calculado**

📍 **CEP:** {cep}
🏙️ **Bairro:** {bairro if bairro else 'Não informado'} - {city}/{state}
📏 **Distância aproximada:** {distance:.1f} km

💰 **Taxa de entrega:** {msg}
⏰ **Tempo estimado:** {self._estimate_delivery_time(distance)}

📦 **Condição especial:**
Pedidos acima de R$ {self.delivery_info['taxa_gratis_acima']:.2f} têm entrega grátis!

📱 {self.phone}"""
                        
                        buttons = [
                            {"text": "💬 Fazer pedido", "url": f"https://wa.me/55{self.phone.replace('(', '').replace(')', '').replace(' ', '').replace('-', '')}?text=Quero fazer um pedido para o CEP {cep}"},
                            {"text": "🔍 Buscar produto", "callback_data": "buscar"}
                        ]
                        
                        return {"text": text, "buttons": buttons}
        
        except Exception as e:
            print(f"Erro calcular frete: {e}")
        
        return self._invalid_cep_response()
    
    def _estimate_distance_by_neighborhood(self, bairro: str) -> float:
        """Estima distância baseada no nome do bairro"""
        if not bairro:
            return 5.0  # Distância padrão
        
        bairro_lower = bairro.lower()
        
        # Bairros próximos ao centro (até 3km) - Ribeirão Preto
        bairros_proximos = ['centro', 'central', 'rebouças', 'campos elíseos', 
                           'alto da boa vista', 'vila seixas', 'vila tibério']
        
        # Bairros intermediários (3-6km)
        bairros_intermediarios = ['jardim paulistano', 'jardim paulista', 'sumaré', 
                                 'alto do ipiranga', 'jardim américa', 'vila virgínia']
        
        # Bairros distantes (6-10km)
        bairros_distantes = ['ribeirânia', 'jardim hélio vergueiro', 'quinta da boa vista', 
                            'jockey club', 'distrito industrial leste']
        
        # Bairros muito distantes (acima de 10km)
        bairros_muito_distantes = ['distrito industrial oeste', 'zona rural', 
                                  'polo industrial', 'anhangüera']
        
        if any(b in bairro_lower for b in bairros_proximos):
            return 2.5
        elif any(b in bairro_lower for b in bairros_intermediarios):
            return 4.5
        elif any(b in bairro_lower for b in bairros_distantes):
            return 8.0
        elif any(b in bairro_lower for b in bairros_muito_distantes):
            return 12.0
        else:
            return 6.0  # Distância padrão
    
    def _estimate_delivery_time(self, distance: float) -> str:
        """Estima tempo de entrega baseado na distância"""
        if distance <= 3:
            return "1-2 horas"
        elif distance <= 6:
            return "2-3 horas"
        elif distance <= 10:
            return "3-4 horas"
        else:
            return "4-5 horas"
    
    async def _get_cep_coordinates(self, cep: str):
        """Obtém coordenadas (latitude, longitude) de um CEP usando Nominatim"""
        try:
            async with aiohttp.ClientSession() as session:
                url = f"https://nominatim.openstreetmap.org/search?postalcode={cep}&country=Brazil&format=json"
                headers = {'User-Agent': 'PharmacyBot/1.0'}
                async with session.get(url, headers=headers) as response:
                    if response.status == 200:
                        data = await response.json()
                        if data and len(data) > 0:
                            return float(data[0]['lat']), float(data[0]['lon'])
        except Exception as e:
            print(f"Erro ao obter coordenadas do CEP {cep}: {e}")
        return None
    
    def _calculate_distance(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Calcula distância em km entre duas coordenadas usando fórmula de Haversine"""
        R = 6371  # Raio da Terra em km
        
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        
        a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
        
        return R * c
    
    def _invalid_cep_response(self) -> dict:
        text = f"""❌ **CEP Inválido**

📦 **Por favor, verifique o CEP e tente novamente.**
📝 **Formato correto:** 12345-678 ou 12345678

💬 **Se precisar de ajuda, entre em contato:**

📱 {self.phone}"""
        buttons = [
            {"text": "💬 WhatsApp", "url": f"https://wa.me/55{self.phone.replace('(', '').replace(')', '').replace(' ', '').replace('-', '')}"},
            {"text": "📍 Localização", "callback_data": "localizacao"}
        ]
        return {"text": text, "buttons": buttons}
    
    def _outside_delivery_area(self, city: str, state: str) -> dict:
        text = f"""📍 **Área de Entrega**

📦 **Seu endereço:** {city}/{state}
❌ **Não entregamos fora de** {self.pharmacy_city}/{self.pharmacy_state}

🏪 **Retire na loja:**
{self.pharmacy_address}

⏰ **Horário para retirada:**
{self.delivery_info['horarios']}

📱 {self.phone}"""
        
        buttons = [
            {"text": "💬 WhatsApp", "url": f"https://wa.me/55{self.phone.replace('(', '').replace(')', '').replace(' ', '').replace('-', '')}"},
            {"text": "📍 Localização", "callback_data": "localizacao"}
        ]
        return {"text": text, "buttons": buttons}
    
    async def _ai_response_schedule(self) -> dict:
        text = f"""🕐 **Horário de Funcionamento:**

⏰ **Segunda a Sexta:** 8h às 20h
⏰ **Sábado:** 8h às 18h
⏰ **Domingo:** Fechado

🚚 **Horário de entrega:**
{self.delivery_info['horarios']}

📱 {self.phone}"""
        
        buttons = [
            {"text": "💬 WhatsApp", "url": f"https://wa.me/55{self.phone.replace('(', '').replace(')', '').replace(' ', '').replace('-', '')}"},
            {"text": "📍 Localização", "callback_data": "localizacao"},
            {"text": "🔍 Buscar produto", "callback_data": "buscar"}
        ]
        
        return {"text": text, "buttons": buttons}
    
    async def _ai_response_general(self, message: str) -> dict:
        text = f"""🤔 **Não entendi completamente sua pergunta.**

💡 **Posso ajudar com:**
• 🔍 Busca de medicamentos
• 📍 Localização e horários
• 💳 Formas de pagamento
• 🚚 Cálculo de frete

📝 **Tente reformular sua pergunta ou escolha uma opção abaixo:**

📱 {self.phone}"""
        
        buttons = [
            {"text": "💬 WhatsApp", "url": f"https://wa.me/55{self.phone.replace('(', '').replace(')', '').replace(' ', '').replace('-', '')}"},
            {"text": "🔍 Buscar produto", "callback_data": "buscar"},
            {"text": "📍 Localização", "callback_data": "localizacao"},
            {"text": "🚚 Calcular frete", "callback_data": "entrega"}
        ]
        
        return {"text": text, "buttons": buttons}
    
    def _emergency_response(self) -> dict:
        text = f"""⚠️ **Estamos aqui para ajudar!**

📞 **Entre em contato diretamente:**

📱 {self.phone}"""
        
        buttons = [
            {"text": "💬 WhatsApp", "url": f"https://wa.me/55{self.phone.replace('(', '').replace(')', '').replace(' ', '').replace('-', '')}"},
            {"text": "🔍 Buscar", "callback_data": "buscar"},
            {"text": "📍 Local", "callback_data": "localizacao"}
        ]
        return {"text": text, "buttons": buttons}
    
    async def _get_products_context(self) -> str:
        @sync_to_async
        def fetch():
            try:
                products = Product.objects.filter(active=True)[:20]
                names = [p.name for p in products]
                return ', '.join(names) if names else 'Nenhum produto cadastrado'
            except Exception as e:
                print(f"Erro ao carregar produtos: {e}")
                return 'Erro ao carregar produtos'
        
        return await fetch()
    
    async def _get_all_products(self) -> list:
        @sync_to_async
        def fetch_all():
            try:
                products = Product.objects.filter(active=True)
                return [
                    {
                        'id': p.id,
                        'name': p.name,
                        'description': p.description or 'Sem descrição',
                        'price': float(p.price) if p.price else 0.0,
                        'stock': p.stock or 0
                    }
                    for p in products
                ]
            except Exception as e:
                print(f"Erro ao buscar produtos: {e}")
                return []
        
        return await fetch_all()