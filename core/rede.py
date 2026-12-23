"""Endereços deste PC na rede local, por onde o celular alcança o app (core/celular.py).

O PC pode estar no cabo ou no Wi-Fi, e ter mais de um endereço: outra placa, VPN, máquina virtual. Só
interessa o de uma placa de verdade, ligada ao roteador (tem gateway). A conexão em uso vem primeiro.
"""
import ctypes
import ipaddress
import os
import socket

_LOCAIS = [ipaddress.ip_network(rede) for rede in ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16')]
#: Endereço fixo do PC quando ele mesmo cria a rede (Ponto de acesso móvel do Windows): não tem gateway.
PONTO_DE_ACESSO = '192.168.137.1'
_CABO, _WIFI = 6, 71


def eh_local(ip):
    """Endereço de rede de casa ou do escritório. Um endereço público nunca serve: ficaria aberto à internet."""
    try:
        return any(ipaddress.ip_address(ip) in rede for rede in _LOCAIS)
    except ValueError:
        return False


class _SockAddr(ctypes.Structure):
    _fields_ = [('familia', ctypes.c_ushort), ('porta', ctypes.c_ushort), ('ip', ctypes.c_ubyte * 4)]


class _Unicast(ctypes.Structure):
    pass


_Unicast._fields_ = [('tamanho', ctypes.c_ulong), ('marcas', ctypes.c_ulong), ('proximo', ctypes.POINTER(_Unicast)),
                     ('endereco', ctypes.POINTER(_SockAddr)), ('tamanho_endereco', ctypes.c_int),
                     ('preenchimento', ctypes.c_int), ('origem_prefixo', ctypes.c_int), ('origem_sufixo', ctypes.c_int), ('situacao', ctypes.c_int)]


class _Adaptador(ctypes.Structure):
    pass


# IP_ADAPTER_ADDRESSES_LH até a métrica (o resto da estrutura não é usado).
_Adaptador._fields_ = [
    ('tamanho', ctypes.c_ulong), ('indice', ctypes.c_ulong), ('proximo', ctypes.POINTER(_Adaptador)),
    ('identificador', ctypes.c_char_p), ('unicast', ctypes.POINTER(_Unicast)), ('anycast', ctypes.c_void_p),
    ('multicast', ctypes.c_void_p), ('dns', ctypes.c_void_p), ('sufixo_dns', ctypes.c_wchar_p),
    ('descricao', ctypes.c_wchar_p), ('nome', ctypes.c_wchar_p), ('mac', ctypes.c_ubyte * 8),
    ('tamanho_mac', ctypes.c_ulong), ('marcas', ctypes.c_ulong), ('mtu', ctypes.c_ulong), ('tipo', ctypes.c_ulong),
    ('operacao', ctypes.c_int), ('indice_v6', ctypes.c_ulong), ('zonas', ctypes.c_ulong * 16),
    ('prefixo', ctypes.c_void_p), ('envio', ctypes.c_uint64), ('recepcao', ctypes.c_uint64),
    ('wins', ctypes.c_void_p), ('gateway', ctypes.c_void_p), ('metrica', ctypes.c_ulong)]


def _adaptadores():
    """(ip, tipo da placa, tem gateway, métrica) de cada endereço IPv4 ativo."""
    ipv4, sem_extras_com_gateway = 2, 0x2 | 0x4 | 0x8 | 0x80
    consultar = ctypes.windll.iphlpapi.GetAdaptersAddresses
    tamanho = ctypes.c_ulong(16 * 1024)
    for _ in range(4):
        memoria = ctypes.create_string_buffer(tamanho.value)
        codigo = consultar(ipv4, sem_extras_com_gateway, None, memoria, ctypes.byref(tamanho))
        if codigo != 111:  # ERROR_BUFFER_OVERFLOW: o tamanho certo voltou em ``tamanho``.
            break
    if codigo:
        return []
    achados, atual = [], ctypes.cast(memoria, ctypes.POINTER(_Adaptador))
    while atual:
        placa = atual.contents
        endereco = placa.unicast if placa.operacao == 1 else None
        while endereco:
            item = endereco.contents
            if item.situacao == 4 and item.endereco.contents.familia == ipv4:  # 4: endereço pronto para uso.
                achados.append(('.'.join(map(str, item.endereco.contents.ip)), placa.tipo, bool(placa.gateway), placa.metrica))
            endereco = item.proximo
        atual = placa.proximo
    return achados


def _da_rota_em_uso():
    """Fora do Windows: o endereço que o sistema usaria para sair (o UDP só escolhe a rota, nada é enviado)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sonda:
        try:
            sonda.connect(('192.0.2.1', 9))
            return [(sonda.getsockname()[0], _CABO, True, 0)]
        except OSError:
            return []


def enderecos():
    """[{'ip', 'tipo'}] que servem para o celular, o da conexão em uso primeiro. tipo: cabo, wifi ou ponto."""
    achados = _adaptadores() if os.name == 'nt' else _da_rota_em_uso()
    validos = [(ip, tipo, gateway, metrica) for ip, tipo, gateway, metrica in achados
               if eh_local(ip) and tipo in (_CABO, _WIFI) and (gateway or ip == PONTO_DE_ACESSO)]
    validos.sort(key=lambda a: (not a[2], a[3]))
    return [{'ip': ip, 'tipo': ('wifi' if tipo == _WIFI else 'cabo') if gateway else 'ponto'}
            for ip, tipo, gateway, _ in validos]
