import json
from time import sleep, time
from datetime import datetime, date, timedelta
from collections import deque
import requests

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

    def __init__(self, access_token="", print_error=True):
        self.access_token = access_token
        self.base_url = "https://api.bling.com.br/Api/v3"
        self.print_error = print_error

    @rate_limiter
    def request(self, method="GET", url="", headers=None, params=None, data=None):

        req_params = params if params != None else {}
        req_headers = headers if headers != None else {}
        req_data = data if data != None else {}

        if self.access_token != "" and self.access_token != None:
            req_headers['Authorization'] = self.access_token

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