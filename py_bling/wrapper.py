import json
from time import sleep, time
from datetime import datetime, date, timedelta
from collections import deque
import requests
import base64
import urllib.parse

# Estrutura para controlar rate limiting
rate_limit_data = {
    'requests_per_second': deque(maxlen=3),  # Últimas 3 requisições
    'daily_requests': 0,  # Contador diário
    'current_date': date.today()  # Data atual para reset diário
}

def rate_limiter(func):
    """Rate limiter decorator to handle API rate limits: 3 requests/second and 120,000 requests/day."""
    def wrapper(*args, **kwargs):
        global rate_limit_data
        
        current_time = time()
        today = date.today()
        
        # Reset contador diário se mudou o dia
        if rate_limit_data['current_date'] != today:
            rate_limit_data['daily_requests'] = 0
            rate_limit_data['current_date'] = today
        
        # Verificar limite diário (120.000 requisições por dia)
        if rate_limit_data['daily_requests'] >= 120000:
            # Calcular tempo até meia-noite para reset
            tomorrow = datetime.combine(today + timedelta(days=1), datetime.min.time())
            sleep_time = (tomorrow - datetime.now()).total_seconds()
            print(f"Limite diário de 120.000 requisições atingido. Aguardando {sleep_time:.0f} segundos até o reset.")
            sleep(sleep_time)
            # Reset após o sleep
            rate_limit_data['daily_requests'] = 0
            rate_limit_data['current_date'] = date.today()
        
        # Verificar limite por segundo (3 requisições por segundo)
        requests_queue = rate_limit_data['requests_per_second']
        
        # Remove requisições antigas (mais de 1 segundo)
        while requests_queue and current_time - requests_queue[0] > 1.0:
            requests_queue.popleft()
        
        # Se já temos 3 requisições no último segundo, aguardar
        if len(requests_queue) >= 3:
            # Calcular quanto tempo aguardar
            oldest_request = requests_queue[0]
            sleep_time = 1.0 - (current_time - oldest_request)
            if sleep_time > 0:
                sleep(sleep_time)
                current_time = time()
        
        # Registrar a nova requisição
        rate_limit_data['requests_per_second'].append(current_time)
        rate_limit_data['daily_requests'] += 1
        
        return func(*args, **kwargs)
    return wrapper


class auth():

    def __init__(self, access_token="", client_id="", client_secret="", print_error=True):
        self.access_token = access_token
        self.client_id = client_id
        self.client_secret = client_secret
        self.base_url = "https://api.bling.com.br/Api/v3"
        self.print_error = print_error
        self.refresh_token = None
        self.token_expires_at = None

    def gerar_url_autorizacao(self, state=None):
        """
        Gera a URL de autorização para o fluxo OAuth 2.0.
        
        Args:
            state (str, optional): Sequência aleatória de caracteres para CSRF protection
            
        Returns:
            str: URL de autorização
            
        Exemplo:
            url = client.gerar_url_autorizacao("estado_aleatorio_123")
            # Redirecione o usuário para esta URL
        """
        if not self.client_id:
            raise ValueError("client_id é obrigatório para gerar URL de autorização")
        
        params = {
            'response_type': 'code',
            'client_id': self.client_id
        }
        
        if state:
            params['state'] = state
        
        query_string = urllib.parse.urlencode(params)
        return f"https://www.bling.com.br/Api/v3/oauth/authorize?{query_string}"

    def trocar_code_por_tokens(self, authorization_code):
        """
        Troca o authorization code pelos tokens de acesso.
        
        Args:
            authorization_code (str): Código de autorização recebido do callback
            
        Returns:
            dict: Dicionário com os tokens ou erro
            
        Exemplo:
            tokens = client.trocar_code_por_tokens("codigo_do_callback")
            if 'access_token' in tokens:
                client.access_token = tokens['access_token']
                client.refresh_token = tokens['refresh_token']
        """
        if not self.client_id or not self.client_secret:
            raise ValueError("client_id e client_secret são obrigatórios")

        # Codificar credenciais em base64
        credentials = f"{self.client_id}:{self.client_secret}"
        credentials_b64 = base64.b64encode(credentials.encode()).decode()

        headers = {
            'Content-Type': 'application/x-www-form-urlencoded',
            'Accept': '1.0',
            'Authorization': f'Basic {credentials_b64}'
        }

        data = {
            'grant_type': 'authorization_code',
            'code': authorization_code
        }

        try:
            response = requests.post(
                'https://api.bling.com.br/Api/v3/oauth/token',
                headers=headers,
                data=data
            )

            if response.status_code == 200:
                token_data = response.json()
                
                # Armazenar tokens na instância
                self.access_token = token_data.get('access_token')
                self.refresh_token = token_data.get('refresh_token')
                
                # Calcular quando o token expira
                expires_in = token_data.get('expires_in', 21600)  # Padrão 6 horas
                self.token_expires_at = time() + expires_in
                
                return token_data
            else:
                error_data = response.json() if response.text else {"error": "Erro desconhecido"}
                if self.print_error:
                    print(f"Erro ao obter tokens: {error_data}")
                return error_data
                
        except Exception as e:
            error = {"error": f"Erro na requisição: {str(e)}"}
            if self.print_error:
                print(error['error'])
            return error

    def renovar_access_token(self, refresh_token=None):
        """
        Renova o access token usando o refresh token.
        
        Args:
            refresh_token (str, optional): Refresh token. Usa o armazenado na instância se não fornecido
            
        Returns:
            dict: Dicionário com os novos tokens ou erro
            
        Exemplo:
            novos_tokens = client.renovar_access_token()
            if 'access_token' in novos_tokens:
                print("Token renovado com sucesso!")
        """
        token_para_usar = refresh_token or self.refresh_token
        
        if not token_para_usar:
            raise ValueError("refresh_token é obrigatório")
            
        if not self.client_id or not self.client_secret:
            raise ValueError("client_id e client_secret são obrigatórios")

        # Codificar credenciais em base64
        credentials = f"{self.client_id}:{self.client_secret}"
        credentials_b64 = base64.b64encode(credentials.encode()).decode()

        headers = {
            'Content-Type': 'application/x-www-form-urlencoded',
            'Accept': '1.0',
            'Authorization': f'Basic {credentials_b64}'
        }

        data = {
            'grant_type': 'refresh_token',
            'refresh_token': token_para_usar
        }

        try:
            response = requests.post(
                'https://api.bling.com.br/Api/v3/oauth/token',
                headers=headers,
                data=data
            )

            if response.status_code == 200:
                token_data = response.json()
                
                # Atualizar tokens na instância
                self.access_token = token_data.get('access_token')
                self.refresh_token = token_data.get('refresh_token')
                
                # Calcular quando o token expira
                expires_in = token_data.get('expires_in', 21600)  # Padrão 6 horas
                self.token_expires_at = time() + expires_in
                
                return token_data
            else:
                error_data = response.json() if response.text else {"error": "Erro desconhecido"}
                if self.print_error:
                    print(f"Erro ao renovar token: {error_data}")
                return error_data
                
        except Exception as e:
            error = {"error": f"Erro na requisição: {str(e)}"}
            if self.print_error:
                print(error['error'])
            return error

    def revogar_token(self, token=None, token_type="access_token", revoke_action=None, revoke_target="user"):
        """
        Revoga um access_token ou refresh_token.
        
        Args:
            token (str, optional): Token para revogar. Usa o access_token da instância se não fornecido
            token_type (str): Tipo do token ("access_token" ou "refresh_token")
            revoke_action (str, optional): Tipo de revogação ("logout" ou "uninstall")
            revoke_target (str): Alvo da revogação ("user" ou "company")
            
        Returns:
            bool: True se revogação foi bem-sucedida, False caso contrário
            
        Exemplo:
            # Revogar apenas o token atual
            sucesso = client.revogar_token()
            
            # Revogar todos os tokens do usuário (logout)
            sucesso = client.revogar_token(revoke_action="logout")
            
            # Desinstalar aplicativo (revoga todos os tokens)
            sucesso = client.revogar_token(revoke_action="uninstall")
        """
        token_para_revogar = token or self.access_token
        
        if not token_para_revogar:
            raise ValueError("token é obrigatório")
            
        if not self.client_id or not self.client_secret:
            raise ValueError("client_id e client_secret são obrigatórios")

        # Codificar credenciais em base64
        credentials = f"{self.client_id}:{self.client_secret}"
        credentials_b64 = base64.b64encode(credentials.encode()).decode()

        headers = {
            'Content-Type': 'application/x-www-form-urlencoded',
            'Authorization': f'Basic {credentials_b64}'
        }

        data = {
            'token': token_para_revogar,
            'token_type_hint': token_type
        }

        # Adicionar parâmetros de revogação avançada se fornecidos
        if revoke_action:
            data['revoke_action'] = revoke_action
        if revoke_target:
            data['revoke_target'] = revoke_target

        try:
            response = requests.post(
                'https://api.bling.com.br/oauth/revoke',
                headers=headers,
                data=data
            )

            if response.status_code == 200:
                # Limpar tokens da instância se foi revogado o token atual
                if token_para_revogar == self.access_token:
                    self.access_token = None
                    self.token_expires_at = None
                    if revoke_action in ["logout", "uninstall"]:
                        self.refresh_token = None
                return True
            else:
                if self.print_error:
                    error_data = response.json() if response.text else {"error": "Erro desconhecido"}
                    print(f"Erro ao revogar token: {error_data}")
                return False
                
        except Exception as e:
            if self.print_error:
                print(f"Erro na requisição de revogação: {str(e)}")
            return False

    def token_ainda_valido(self, margem_segundos=300):
        """
        Verifica se o access token ainda é válido.
        
        Args:
            margem_segundos (int): Margem de segurança em segundos (padrão: 5 minutos)
            
        Returns:
            bool: True se token ainda é válido, False caso contrário
        """
        if not self.access_token or not self.token_expires_at:
            return False
        
        return time() < (self.token_expires_at - margem_segundos)

    def renovar_automaticamente_se_necessario(self):
        """
        Renova automaticamente o access token se estiver próximo do vencimento.
        
        Returns:
            bool: True se não foi necessário renovar ou se renovação foi bem-sucedida
        """
        if self.token_ainda_valido():
            return True
            
        if not self.refresh_token:
            if self.print_error:
                print("Token expirado e nenhum refresh_token disponível")
            return False
            
        resultado = self.renovar_access_token()
        return 'access_token' in resultado

    @rate_limiter
    def request(self, method="GET", url="", headers=None, params=None, data=None):
        
        # Tentar renovar token automaticamente se necessário
        if not self.renovar_automaticamente_se_necessario():
            if self.print_error:
                print("Token expirado e não foi possível renovar automaticamente")

        req_params = params if params != None else {}
        req_headers = headers if headers != None else {}
        req_data = data if data != None else {}

        # Usar formato Bearer para OAuth tokens
        if self.access_token != "" and self.access_token != None:
            if self.access_token.startswith('Bearer '):
                req_headers['Authorization'] = self.access_token
            else:
                req_headers['Authorization'] = f'Bearer {self.access_token}'

        while True:

            match method:
                case "GET":
                    response = requests.get(url=url, params=req_params, headers=req_headers, data=req_data)
                case "PUT":
                    response = requests.put(url=url, params=req_params, headers=req_headers, data=req_data)
                case "POST":
                    response = requests.post(url=url, params=req_params, headers=req_headers, data=req_data)
                case "DELETE":
                    response = requests.delete(url=url, params=req_params, headers=req_headers, data=req_data)
                case "HEAD":
                    response = requests.head(url=url, params=req_params, headers=req_headers, data=req_data)
                case "OPTIONS":
                    response = requests.options(url=url, params=req_params, headers=req_headers, data=req_data)

            if response.status_code == 200 or response.status_code == 201:
                return response
            elif response.status_code != 429:
                if self.print_error:
                    try:
                        response_json = response.json()
                        message = response_json['message'] if 'message' in response_json else ""
                        json_content = response_json
                    except:
                        message = ""
                        json_content = response.text
                    
                    print(f"""Erro no retorno da API do Bling
Mensagem: {message}
URL: {url}
Metodo: {method}
Parametros: {req_params}
Headers: {req_headers}
Data: {req_data}
Resposta JSON: {json_content}""")
                if response.status_code == 403 or response.status_code == 404:
                    return None
                else:
                    break
            else:
                sleep(10)

class produtos(auth):

    def ver_produtos(self, all_pages=True, page=1, limite=100, **kwargs):
        """
        Buscar produtos cadastrados.
        
        Args:
            all_pages (bool): Se True, busca todas as páginas automaticamente (padrão: True)
            page (int): Número da página para retornar (padrão: 1)
            limite (int): Quantidade de registros por página (máximo: 100, padrão: 100)
            **kwargs: Parâmetros opcionais de filtro como:
                - criterio: Critério de ordenação (id, nome, codigo, preco, etc.)
                - tipo: Tipo de ordenação (ASC ou DESC)
                - dataInclusao: Data de inclusão (formato: YYYY-MM-DD)
                - dataAlteracao: Data de alteração (formato: YYYY-MM-DD)
                - codigo: Código do produto
                - nome: Nome do produto (busca parcial)
                - situacao: Situação do produto (Ativo, Inativo)
                - formato: Formato do produto (S - Simples, V - com Variações, E - com Composição)
                - tipo_produto: Tipo do produto (P - Produto, S - Serviço)
                - categoria: ID da categoria
                - estoque_minimo: Filtro por estoque mínimo
                - estoque_maximo: Filtro por estoque máximo
                
        Returns:
            dict: Dados dos produtos ou dict vazio se falhou
            
        Documentação: https://developer.bling.com.br/referencia#/Produtos/get_produtos
        """
        
        asct = True  # Acesso Só Com Token

        if asct and (self.access_token == "" or self.access_token == None or type(self.access_token) != str):
            print("Token inválido")
            return {}

        url = self.base_url + "/produtos"

        params = {
            'pagina': page,
            'limite': limite
        }

        # Adicionar parâmetros opcionais de filtro
        if kwargs:
            for key, value in kwargs.items():
                params[key] = value

        response = self.request("GET", url=url, params=params)

        if response:
            if all_pages:
                json_response = response.json()
                
                # Verificar se existe a estrutura de dados esperada
                if 'data' not in json_response:
                    return json_response
                
                produtos_list = json_response['data']
                
                # Continuar buscando páginas enquanto houver dados
                while len(json_response['data']) == limite:  # Se retornou a quantidade máxima, pode haver mais páginas
                    page += 1
                    params['pagina'] = page
                    response2 = self.request("GET", url=url, params=params)

                    if response2:
                        json_response2 = response2.json()
                        if 'data' in json_response2 and json_response2['data']:
                            produtos_list.extend(json_response2['data'])
                            json_response = json_response2
                        else:
                            break
                    else:
                        break

                # Atualizar a resposta final com todos os produtos
                json_response['data'] = produtos_list
                return json_response
            else:
                return response.json()
        else:
            return {}
    
    def ver_produto(self, id_produto):
        """
        Buscar produto por ID.
        
        Args:
            id_produto (int): ID do produto no Bling
            
        Returns:
            dict: Dados do produto ou dict vazio se falhou
            
        Documentação: https://developer.bling.com.br/referencia#/Produtos/get_produtos__idProduto_
        """
        
        asct = True  # Acesso Só Com Token

        if asct and (self.access_token == "" or self.access_token == None or type(self.access_token) != str):
            print("Token inválido")
            return {}

        url = self.base_url + f"/produtos/{id_produto}"

        response = self.request("GET", url=url)

        if response:
            return response.json()
        else:
            return {}
    
    def criar_produto(self, nome, codigo, **kwargs):
        """
        Criar um novo produto.
        
        Args:
            nome (str): Nome do produto
            codigo (str): Código do produto
            **kwargs: Dados opcionais do produto como:
                - descricao: Descrição do produto
                - unidade: Unidade de medida
                - preco: Preço do produto
                - tipo: Tipo do produto (P - Produto, S - Serviço)
                - situacao: Situação (A - Ativo, I - Inativo)
                - formato: Formato (S - Simples, V - com Variações, E - com Composição)
                - categoria: Dados da categoria
                - estoque: Dados de estoque
                - actionEstoque: Ação do estoque (S - Subtrair, N - Não subtrair)
                - dimensoes: Dimensões do produto
                - tributacao: Dados de tributação
                - midia: Mídias do produto
                
        Returns:
            dict: Dados do produto criado ou dict vazio se falhou
            
        Documentação: https://developer.bling.com.br/referencia#/Produtos/post_produtos
        """
        
        asct = True  # Acesso Só Com Token

        if asct and (self.access_token == "" or self.access_token == None or type(self.access_token) != str):
            print("Token inválido")
            return {}

        url = self.base_url + "/produtos"
        
        # Dados obrigatórios
        data = {
            "nome": nome,
            "codigo": codigo
        }
        
        # Adicionar parâmetros opcionais
        if kwargs:
            for key, value in kwargs.items():
                data[key] = value

        response = self.request("POST", url=url, data=json.dumps(data), headers={"Content-Type": "application/json"})

        if response:
            return response.json()
        else:
            return {}
    
    def editar_produto(self, id_produto, **kwargs):
        """
        Atualizar um produto existente.
        
        Args:
            id_produto (int): ID do produto no Bling
            **kwargs: Campos para atualizar como nome, codigo, descricao, preco, etc.
            
        Returns:
            dict: Dados do produto atualizado ou dict vazio se falhou
            
        Documentação: https://developer.bling.com.br/referencia#/Produtos/put_produtos__idProduto_
        """
        
        asct = True  # Acesso Só Com Token

        if asct and (self.access_token == "" or self.access_token == None or type(self.access_token) != str):
            print("Token inválido")
            return {}

        url = self.base_url + f"/produtos/{id_produto}"
        
        # Montar dados para atualização
        data = {}
        if kwargs:
            for key, value in kwargs.items():
                data[key] = value

        response = self.request("PUT", url=url, data=json.dumps(data), headers={"Content-Type": "application/json"})

        if response:
            return response.json()
        else:
            return {}
    
    def deletar_produto(self, id_produto):
        """
        Excluir um produto.
        
        Args:
            id_produto (int): ID do produto no Bling
            
        Returns:
            dict: Resposta de sucesso ou dict vazio se falhou
            
        Documentação: https://developer.bling.com.br/referencia#/Produtos/delete_produtos__idProduto_
        """
        
        asct = True  # Acesso Só Com Token

        if asct and (self.access_token == "" or self.access_token == None or type(self.access_token) != str):
            print("Token inválido")
            return {}

        url = self.base_url + f"/produtos/{id_produto}"

        response = self.request("DELETE", url=url)

        if response:
            return response.json()
        else:
            return {}