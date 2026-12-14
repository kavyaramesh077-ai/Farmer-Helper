
import streamlit as st
import requests
import uuid
import time

from io import BytesIO
from google import genai
from google.genai import types, errors
from gtts import gTTS

# =====================================================
# PAGE CONFIGURATION
# =====================================================

st.set_page_config(
    page_title="Farmer Helper",
    page_icon="🌾",
    layout="wide"
)

MODEL = "gemini-3.5-flash-lite"

LANGUAGES = {
    "English": "en",
    "Tamil": "ta",
    "Kannada": "kn",
    "Telugu": "te",
    "Hindi": "hi",
    "Malayalam": "ml",
    "Marathi": "mr",
    "Bengali": "bn",
    "Punjabi": "pa"
}

SYSTEM_INSTRUCTION = """
You are Farmer Helper, a helpful AI farming assistant.

Help users with:
- Crop cultivation
- Soil management
- Fertilizer information
- Irrigation
- General farming practices
- Weather-related farming guidance
- Preliminary observations of crop images

Rules:
1. Use simple language.
2. Give clear and practical explanations.
3. Ask follow-up questions when details are missing.
4. Describe only what is visible in uploaded images.
5. Do not claim that an image proves a crop disease.
6. Explain that image-based disease observations are preliminary.
7. Never invent weather data, prices or scientific facts.
8. Recommend consulting a qualified agricultural expert
   before major crop-treatment decisions.
9. Remember the context of the current conversation.
"""

# =====================================================
# CUSTOM DESIGN
# =====================================================

st.markdown("""
<style>

.main-title {
    font-size: 32px;
    font-weight: 700;
    margin-bottom: 0px;
}

.subtitle {
    color: #888888;
    font-size: 15px;
}

.stChatMessage {
    border-radius: 14px;
}

section[data-testid="stSidebar"] {
    min-width: 270px;
}

</style>
""", unsafe_allow_html=True)

# =====================================================
# SESSION STATE
# =====================================================

if "chats" not in st.session_state:

    first_id = str(uuid.uuid4())

    st.session_state.chats = {
        first_id: {
            "title": "New chat",
            "messages": [],
            "gemini_chat": None
        }
    }

    st.session_state.active_chat_id = first_id

if "language" not in st.session_state:
    st.session_state.language = "English"

if "voice_output" not in st.session_state:
    st.session_state.voice_output = True

# Reset old Gemini connections once after this update

APP_SESSION_VERSION = "gemini-client-persistence-fix-1"

if st.session_state.get("_app_session_version") != APP_SESSION_VERSION:

    st.session_state["gemini_client"] = None

    for saved_chat in st.session_state.chats.values():
        saved_chat["gemini_chat"] = None

    st.session_state["_app_session_version"] = APP_SESSION_VERSION

# =====================================================
# GEMINI CONNECTION
# =====================================================

def get_client():

    if (
        "gemini_client" not in st.session_state
        or st.session_state.gemini_client is None
    ):

        api_key = st.secrets["GEMINI_API_KEY"]

        st.session_state.gemini_client = genai.Client(
            api_key=api_key
        )

    return st.session_state.gemini_client

def create_gemini_chat(client):

    return client.chats.create(
        model=MODEL,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION
        )
    )

# =====================================================
# WEATHER FUNCTION
# =====================================================

def get_weather(city):

    try:

        geo_url = "https://geocoding-api.open-meteo.com/v1/search"

        geo_response = requests.get(
            geo_url,
            params={
                "name": city,
                "count": 1,
                "language": "en",
                "format": "json"
            },
            timeout=15
        )

        geo_response.raise_for_status()

        geo_data = geo_response.json()

        if not geo_data.get("results"):
            return None

        location = geo_data["results"][0]

        weather_url = "https://api.open-meteo.com/v1/forecast"

        weather_response = requests.get(
            weather_url,
            params={
                "latitude": location["latitude"],
                "longitude": location["longitude"],
                "daily": [
                    "temperature_2m_max",
                    "temperature_2m_min",
                    "precipitation_probability_max"
                ],
                "forecast_days": 5,
                "timezone": "auto"
            },
            timeout=15
        )

        weather_response.raise_for_status()

        return {
            "location": location,
            "forecast": weather_response.json()["daily"]
        }

    except requests.RequestException as error:

        st.error(f"Weather service error: {error}")

        return None

# =====================================================
# VOICE OUTPUT
# =====================================================

def generate_voice(text, language):

    audio_buffer = BytesIO()

    speech = gTTS(
        text=text,
        lang=LANGUAGES[language]
    )

    speech.write_to_fp(audio_buffer)

    audio_buffer.seek(0)

    return audio_buffer.getvalue()

# =====================================================
# SIDEBAR
# =====================================================

with st.sidebar:

    st.title("🌾 Farmer Helper")

    st.caption("Your AI farming companion")

    st.divider()

    # New Chat

    if st.button("＋ New Chat", use_container_width=True):

        new_id = str(uuid.uuid4())

        st.session_state.chats[new_id] = {
            "title": "New chat",
            "messages": [],
            "gemini_chat": None
        }

        st.session_state.active_chat_id = new_id

        st.rerun()

    st.subheader("Your conversations")

    # Previous Chats

    for chat_id, chat_data in reversed(
        list(st.session_state.chats.items())
    ):

        if st.button(
            "💬 " + chat_data["title"][:30],
            key="chat_" + chat_id,
            use_container_width=True
        ):

            st.session_state.active_chat_id = chat_id

            st.rerun()

    st.divider()

    # Language Selection

    st.subheader("🌐 Language")

    st.session_state.language = st.selectbox(
        "Choose your language",
        list(LANGUAGES.keys()),
        index=list(LANGUAGES.keys()).index(
            st.session_state.language
        )
    )

    # Voice Output

    st.session_state.voice_output = st.checkbox(
        "🔊 Enable voice responses",
        value=st.session_state.voice_output
    )

    st.divider()

    # Weather Section

    with st.expander("🌦️ 5-Day Weather Forecast"):

        city = st.text_input(
            "Enter village or city",
            placeholder="Example: Hosur"
        )

        if st.button("Get Weather", use_container_width=True):

            if city.strip():

                weather = get_weather(city.strip())

                if weather:

                    location = weather["location"]

                    forecast = weather["forecast"]

                    st.success(
                        f"{location['name']}, "
                        f"{location.get('admin1', '')}"
                    )

                    for i in range(len(forecast["time"])):

                        st.markdown(
                            f"**{forecast['time'][i]}**"
                        )

                        st.write(
                            "Maximum:",
                            forecast["temperature_2m_max"][i],
                            "°C"
                        )

                        st.write(
                            "Minimum:",
                            forecast["temperature_2m_min"][i],
                            "°C"
                        )

                        st.write(
                            "Rain probability:",
                            forecast[
                                "precipitation_probability_max"
                            ][i],
                            "%"
                        )

                        st.divider()

            else:

                st.warning("Enter a city name.")

    # Clear Current Chat

    if st.button(
        "🗑️ Clear Current Chat",
        use_container_width=True
    ):

        current_id = st.session_state.active_chat_id

        st.session_state.chats[current_id] = {
            "title": "New chat",
            "messages": [],
            "gemini_chat": None
        }

        st.rerun()

# =====================================================
# MAIN CHAT AREA
# =====================================================

current_id = st.session_state.active_chat_id

current_chat = st.session_state.chats[current_id]

st.markdown(
    '<div class="main-title">🌾 Farmer Helper</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div class="subtitle">'
    'Ask anything about farming, crops, soil and agriculture.'
    '</div>',
    unsafe_allow_html=True
)

st.divider()

# =====================================================
# WELCOME SCREEN
# =====================================================

if not current_chat["messages"]:

    st.markdown("### 👋 Welcome to Farmer Helper!")

    st.write("How can I help you with farming today?")

    col1, col2 = st.columns(2)

    with col1:

        st.info(
            "🌱 **Crop guidance**\n\n"
            "Ask about crop cultivation and fertilizers."
        )

        st.info(
            "🌧️ **Weather guidance**\n\n"
            "Check forecasts for your location."
        )

    with col2:

        st.info(
            "📸 **Crop image analysis**\n\n"
            "Upload a crop or leaf photograph."
        )

        st.info(
            "💧 **Soil and irrigation**\n\n"
            "Learn about soil and water management."
        )

# =====================================================
# DISPLAY CHAT HISTORY
# =====================================================

for message in current_chat["messages"]:

    with st.chat_message(message["role"]):

        st.markdown(message["content"])

        if message.get("image_bytes"):

            for image_data in message["image_bytes"]:

                st.image(
                    image_data,
                    width=250
                )

        if message.get("audio_bytes"):

            st.audio(
                message["audio_bytes"],
                format="audio/mp3"
            )

# =====================================================
# CHAT INPUT
# =====================================================

user_input = st.chat_input(
    "Message Farmer Helper...",
    accept_file=True,
    file_type=["jpg", "jpeg", "png"],
    accept_audio=True,
    audio_sample_rate=16000
)

# =====================================================
# PROCESS USER MESSAGE
# =====================================================

if user_input:

    question = user_input.text.strip()

    uploaded_files = user_input.files or []

    audio_recording = user_input.audio

    if not question and not uploaded_files and not audio_recording:

        st.warning(
            "Please enter a question or attach an image/audio."
        )

    else:

        try:

            client = get_client()

            language = st.session_state.language

            contents = []

            contents.append(
                f"""
                Please reply in {language}.
                Use simple words and explain clearly.

                User's question:
                {question if question else "Please understand the attached input and help me."}
                """
            )

            image_data_list = []

            # Add Images

            for uploaded_file in uploaded_files:

                image_bytes = uploaded_file.getvalue()

                image_data_list.append(image_bytes)

                image_part = types.Part.from_bytes(
                    data=image_bytes,
                    mime_type=uploaded_file.type
                )

                contents.append(image_part)

            # Add Audio

            if audio_recording:

                audio_part = types.Part.from_bytes(
                    data=audio_recording.getvalue(),
                    mime_type=audio_recording.type
                )

                contents.append(audio_part)

                contents.append(
                    "Listen to the audio, understand the spoken "
                    "question, and answer in the selected language."
                )

            # Display User Message

            display_text = question

            if uploaded_files:

                display_text += "\n\n📸 Image attached."

            if audio_recording:

                display_text += "\n\n🎤 Voice recording attached."

            if not display_text:

                display_text = (
                    "Please analyse my attached image or voice message."
                )

            current_chat["messages"].append({
                "role": "user",
                "content": display_text,
                "image_bytes": image_data_list
            })

            # Set Chat Title

            if current_chat["title"] == "New chat":

                if question:

                    current_chat["title"] = question[:30]

                elif uploaded_files:

                    current_chat["title"] = "Crop image analysis"

                else:

                    current_chat["title"] = "Voice question"

            with st.chat_message("user"):

                st.markdown(display_text)

                for image_data in image_data_list:

                    st.image(
                        image_data,
                        width=250
                    )

            # Create Gemini Conversation

            if current_chat["gemini_chat"] is None:

                current_chat["gemini_chat"] = create_gemini_chat(
                    client
                )

            # =================================================
            # GEMINI RESPONSE WITH AUTOMATIC 503 RETRY
            # =================================================

            with st.chat_message("assistant"):

                with st.spinner(
                    "Farmer Helper is thinking... 🌱"
                ):

                    response = None

                    for attempt in range(3):

                        try:

                            response = current_chat[
                                "gemini_chat"
                            ].send_message(contents)

                            break

                        except errors.APIError as error:

                            if (
                                getattr(error, "code", None) == 503
                                and attempt < 2
                            ):

                                wait_time = 2 ** (attempt + 1)

                                st.warning(
                                    f"Gemini is busy. "
                                    f"Retrying in {wait_time} seconds..."
                                )

                                time.sleep(wait_time)

                            else:

                                raise

                    if response is None:

                        raise Exception(
                            "Gemini could not respond. Please try again."
                        )

                    answer = (
                        response.text
                        or "Sorry, I could not generate an answer."
                    )

                    st.markdown(answer)

                    audio_bytes = None

                    # Voice Response

                    if st.session_state.voice_output:

                        try:

                            audio_bytes = generate_voice(
                                answer,
                                language
                            )

                            st.audio(
                                audio_bytes,
                                format="audio/mp3"
                            )

                        except Exception as voice_error:

                            st.warning(
                                "Voice response unavailable: "
                                + str(voice_error)
                            )

            # Save Assistant Response

            current_chat["messages"].append({
                "role": "assistant",
                "content": answer,
                "audio_bytes": audio_bytes
            })

            st.rerun()

        except KeyError:

            st.error(
                "Gemini API key is missing. "
                "Check your .streamlit/secrets.toml file."
            )

        except errors.APIError as error:

            st.error(
                f"Gemini API error: {error}"
            )

        except Exception as error:

            error_message = str(error)

            # Reset a closed Gemini connection

            if "client has been closed" in error_message.lower():

                st.session_state.gemini_client = None

                current_chat["gemini_chat"] = None

                st.error(
                    "The Gemini connection was closed and has been reset. "
                    "Please send your message again."
                )

            else:

                st.error(
                    f"Something went wrong: {error}"
                )

# =====================================================
# FOOTER
# =====================================================

st.divider()

st.caption(
    "🌾 Farmer Helper | AI-powered agricultural assistant"
)