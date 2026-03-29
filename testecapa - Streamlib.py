import requests
import streamlit as st
from requests.exceptions import ConnectionError, HTTPError, RequestException, Timeout


API_URL = "https://store.steampowered.com/api/storesearch/"
DEFAULT_LIMIT = 8
REQUEST_TIMEOUT = 8


class SteamSearchError(Exception):
    """Erro específico para falhas na busca da Steam."""


def init_state() -> None:
    if "search_query" not in st.session_state:
        st.session_state.search_query = ""
    if "selected_game" not in st.session_state:
        st.session_state.selected_game = None
    if "last_rendered_query" not in st.session_state:
        st.session_state.last_rendered_query = ""


def pick_image_url(item: dict) -> str | None:
    """Escolhe a melhor imagem disponível com fallback."""
    for key in (
        "large_capsule_image",
        "capsule_image",
        "header_image",
        "tiny_image",
        "image",
    ):
        value = item.get(key)
        if value:
            return value
    return None


@st.cache_data(ttl=300, show_spinner=False)
def search_steam_games(term: str, limit: int = DEFAULT_LIMIT) -> list[dict]:
    params = {
        "term": term,
        "l": "portuguese",
        "cc": "BR",
    }

    headers = {
        "User-Agent": "Mozilla/5.0"
    }

    try:
        response = requests.get(
            API_URL,
            params=params,
            headers=headers,
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
    except Timeout as exc:
        raise SteamSearchError("A requisição para a Steam expirou.") from exc
    except ConnectionError as exc:
        raise SteamSearchError("Falha de conexão ao acessar a Steam.") from exc
    except HTTPError as exc:
        code = getattr(response, "status_code", "desconhecido")
        raise SteamSearchError(f"Erro HTTP ao consultar a Steam: {code}.") from exc
    except RequestException as exc:
        raise SteamSearchError("Erro inesperado de rede ao consultar a Steam.") from exc

    try:
        payload = response.json()
    except ValueError as exc:
        raise SteamSearchError("A resposta da Steam não veio em JSON válido.") from exc

    items = payload.get("items", [])
    if not isinstance(items, list):
        raise SteamSearchError("Formato inesperado da resposta da Steam.")

    results = []
    for item in items[:limit]:
        if not isinstance(item, dict):
            continue

        results.append(
            {
                "appid": item.get("appid", "N/D"),
                "name": item.get("name", "Sem nome"),
                "image_url": pick_image_url(item),
                "type": item.get("type", ""),
            }
        )

    return results


def build_live_search_component():
    html = """
    <div class="steam-search-box">
        <label class="steam-label">Buscar jogo</label>
        <input id="steam-search-input" type="text" placeholder="Digite o nome de um jogo..." autocomplete="off" />
        <div class="steam-hint">Autocomplete visual em tempo real</div>
    </div>
    """

    css = """
    .steam-search-box {
        width: 100%;
        font-family: inherit;
    }

    .steam-label {
        display: block;
        margin-bottom: 0.4rem;
        font-size: 0.95rem;
        font-weight: 600;
    }

    #steam-search-input {
        width: 100%;
        box-sizing: border-box;
        padding: 0.9rem 1rem;
        border-radius: 14px;
        border: 1px solid var(--st-border-color);
        background: var(--st-background-color);
        color: var(--st-text-color);
        outline: none;
        font-size: 1rem;
    }

    #steam-search-input:focus {
        border-color: var(--st-primary-color);
    }

    .steam-hint {
        margin-top: 0.45rem;
        font-size: 0.8rem;
        opacity: 0.75;
    }
    """

    js = """
    export default function(component) {
        const { parentElement, data, setStateValue } = component;

        const input = parentElement.querySelector("#steam-search-input");
        if (!input) return;

        const initialValue = (data && typeof data.value === "string") ? data.value : "";
        input.value = initialValue;

        input.addEventListener("input", () => {
            setStateValue("query", input.value);
        });
    }
    """

    return st.components.v2.component(
        "steam_live_search_box",
        html=html,
        css=css,
        js=js,
    )


def render_selected_game() -> None:
    selected = st.session_state.selected_game
    if not selected:
        return

    st.markdown("### Jogo selecionado")
    with st.container(border=True):
        col_img, col_txt = st.columns([1, 4], vertical_alignment="center")

        with col_img:
            image_url = selected.get("image_url")
            if image_url:
                st.image(image_url, use_container_width=True)
            else:
                st.info("Sem imagem")

        with col_txt:
            st.subheader(selected.get("name", "Sem nome"))
            st.write(f"**AppID:** `{selected.get('appid', 'N/D')}`")
            st.caption("Selecionado")

    st.divider()


def render_results(results: list[dict]) -> None:
    if not results:
        st.info("Nenhum resultado encontrado.")
        return

    st.markdown("### Sugestões")

    for idx, game in enumerate(results):
        appid = game.get("appid", idx)
        is_selected = (
            st.session_state.selected_game is not None
            and st.session_state.selected_game.get("appid") == appid
        )

        with st.container(border=True):
            col_img, col_txt, col_btn = st.columns([1, 4, 1], vertical_alignment="center")

            with col_img:
                image_url = game.get("image_url")
                if image_url:
                    st.image(image_url, width=70)
                else:
                    st.info("Sem imagem")

            with col_txt:
                st.markdown(f"**{game.get('name', 'Sem nome')}**")
                st.caption(f"AppID: `{appid}`")
                if is_selected:
                    st.success("Selecionado")

            with col_btn:
                if st.button("Selecionar", key=f"pick_{appid}", use_container_width=True):
                    st.session_state.selected_game = game
                    st.rerun()

        st.divider()


def main() -> None:
    st.set_page_config(
        page_title="Steam Game Finder",
        page_icon="🎮",
        layout="wide",
    )

    init_state()

    st.title("🔎 Buscador de jogos da Steam")
    st.caption("Digite o nome do jogo e veja sugestões visuais em tempo real.")

    search_component = build_live_search_component()
    result = search_component(
        data={"value": st.session_state.search_query},
        key="steam_live_search_box_instance",
        on_query_change=lambda: None,
    )

    query = getattr(result, "query", st.session_state.search_query)
    if query is None:
        query = ""
    query = query.strip()

    col_clear_search, col_clear_selected = st.columns([1, 1])
    with col_clear_search:
        if st.button("Limpar busca", use_container_width=True):
            st.session_state.search_query = ""
            st.session_state.selected_game = None
            st.rerun()

    with col_clear_selected:
        if st.button("Limpar seleção", use_container_width=True):
            st.session_state.selected_game = None
            st.rerun()

    if query != st.session_state.last_rendered_query:
        st.session_state.selected_game = None
        st.session_state.last_rendered_query = query

    st.session_state.search_query = query

    if not query:
        st.info("Digite algo para começar.")
        return

    if len(query) < 2:
        st.warning("Digite pelo menos 2 caracteres.")
        return

    try:
        with st.spinner("Buscando..."):
            results = search_steam_games(query, DEFAULT_LIMIT)
    except SteamSearchError as exc:
        st.error(str(exc))
        return

    render_selected_game()
    render_results(results)


if __name__ == "__main__":
    main()