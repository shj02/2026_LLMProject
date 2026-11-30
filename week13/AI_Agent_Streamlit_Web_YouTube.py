import streamlit as st
from dotenv import load_dotenv
from openai import OpenAI
from langchain_core.tools import tool
from datetime import datetime
import os
import pytz

from langchain_openai import ChatOpenAI  # LangChain Chatbot class using OpenAI models
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage, ToolMessage

# Import DuckDuckGo Search Tools
from langchain_community.tools import DuckDuckGoSearchResults           
from langchain_community.utilities import DuckDuckGoSearchAPIWrapper

# Import YouTube Search Tools
# from youtube_search import YoutubeSearch
from yt_dlp import YoutubeDL
from langchain_community.document_loaders import YoutubeLoader
from typing import List

# Load environment variables from .env file
load_dotenv()

# Input api_key in the sidebar
with st.sidebar:
    strOpenAI_API_Key = os.getenv('OPENAI_API_KEY')  # Get API key from .env file  

# Call OpenAI() method
client = OpenAI(api_key = strOpenAI_API_Key)

LLM = ChatOpenAI(model="gpt-4o-mini")   # Initialize LangChain Chatbot model

# Define tool function to get current time
@tool       # @tool decorator uses langchain's tool system
def get_current_time(timezone: str, location: str) -> str:
    """현재 시각을 반환하는 함수."""
    try:
        tz = pytz.timezone(timezone)
        now = datetime.now(tz).strftime("%Y-%m-%d %H:%M:%S")
        result = f'{timezone} ({location}) 현재시각 {now}'
        print(result)
        return result
    except pytz.UnknownTimeZoneError:
        return f"알 수 없는 타임존: {timezone}"

# Define tool function to perform web search
@tool
def get_web_search(query: str, search_period: str) -> str:	    
    
    """
    웹 검색을 수행하는 함수.

    Args:
        query (str): 검색어
        search_period (str): 검색 기간 (e.g., "w" for past week, "m" for past month, "y" for past year)	

    Returns:
        str: 검색 결과
    """
    wrapper = DuckDuckGoSearchAPIWrapper(region="kr-kr", time=search_period)

    print('-------- WEB SEARCH --------')
    print(query)
    print(search_period)

    search = DuckDuckGoSearchResults(
        api_wrapper=wrapper,
        # source="news",
        results_separator=';\n'
    )

    docs = search.invoke(query)
    return docs

# # Define tool function to perform YouTube search
# def duration_to_seconds(duration):
#     parts = list(map(int, duration.split(':')))
#     if len(parts) == 3:  # HH:MM:SS
#         h, m, s = parts
#     elif len(parts) == 2:  # MM:SS
#         h = 0
#         m, s = parts
#     else:  # Single number (assume minutes)
#         h = 0
#         m = parts[0]
#         s = 0
#     return h * 3600 + m * 60 + s

# @tool
# def get_youtube_search(query: str) -> List:		
#     """
#     유튜브 검색을 한 뒤, 영상들의 내용을 반환하는 함수.

#     Args:
#         query (str): 검색어

#     Returns:
#         List: 검색 결과
#     """
#     print('-------- YOUTUBE SEARCH --------')
#     print(query)

#     videos = YoutubeSearch(query, max_results=5).to_dict()

#     # Skip videos longer than 6 minutes (360 seconds)
#     videos = [v for v in videos if duration_to_seconds(v['duration']) <= 360]

#     for video in videos:
#         video_url = 'http://youtube.com' + video['url_suffix']

#         loader = YoutubeLoader.from_youtube_url(
#             video_url, 
#             language=['ko', 'en'] # Subtitle languages
#         )
        
#         video['video_url'] = video_url
#         video['content'] = loader.load()

#     return videos


# Define tool function to perform YouTube search

@tool
def get_youtube_search(query: str) -> List:
    """
    유튜브 검색을 한 뒤, 영상들의 내용을 반환하는 함수.

    Args:
        query (str): 검색어

    Returns:
        List: 검색 결과
    """

    print('-------- YOUTUBE SEARCH --------')
    print(query)

    # yt-dlp를 이용한 유튜브 검색
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
    }

    with YoutubeDL(ydl_opts) as ydl:
        search_results = ydl.extract_info(
            f"ytsearch20:{query}",
            download=False
        )

    videos = []

    for video in search_results.get('entries', []):
        if not video:
            continue

        video_id = video.get('id')
        duration = video.get('duration')

        # 영상 ID 또는 재생 시간이 없는 경우 제외
        if not video_id or duration is None:
            continue

        duration = int(duration)

        # 6분 이하 영상만 검색
        if duration > 360:
            continue

        # 영상 길이 변환
        if duration >= 3600:
            duration_str = (
                f"{duration // 3600:02d}:"
                f"{(duration % 3600) // 60:02d}:"
                f"{duration % 60:02d}"
            )
        else:
            duration_str = (
                f"{duration // 60:02d}:"
                f"{duration % 60:02d}"
            )

        video_url = f"https://www.youtube.com/watch?v={video_id}"

        video_data = {
            'title': video.get('title', ''),
            'url_suffix': f"/watch?v={video_id}",
            'video_url': video_url,
            'duration': duration_str
        }

        # 유튜브 자막 및 영상 내용 가져오기
        # loader = YoutubeLoader.from_youtube_url(
        #     video_url,
        #     language=['ko', 'en']
        # )

        # video_data['content'] = loader.load()


        # 유튜브 자막 및 영상 내용 가져오기
        try:
            loader = YoutubeLoader.from_youtube_url(
                video_url,
                language=['ko', 'en']
            )

            docs = loader.load()

            video_data['content'] = "\n".join(
                doc.page_content for doc in docs
            )

        except Exception as e:
            print(f"자막 가져오기 실패: {video_url}")
            print(e)

            # 자막을 가져오지 못해도 영상 정보는 유지
            video_data['content'] = "자막을 가져올 수 없는 영상입니다."


        videos.append(video_data)

    return videos


# Binding tools to the LLM
tools = [get_current_time, get_web_search, get_youtube_search]
tool_dict = {
    "get_current_time": get_current_time, 
    "get_web_search": get_web_search,
    "get_youtube_search": get_youtube_search
}
LLM_with_tools = LLM.bind_tools(tools)

# Function to handle user messages and get AI response
# def get_ai_response(messages):
#     response = LLM_with_tools.stream(messages) # LLM.stream() -> LLM_with_tools.stream() 
    
#     gathered = None             # Gathered variable to accumulate chunks
#     for chunk in response:
#         yield chunk
        
#         if gathered is None:    # Initialize gathered on first chunk
#             gathered = chunk
#         else:
#             gathered += chunk
 
#     if gathered.tool_calls:     # If there are tool calls in the gathered response 
#         st.session_state.messages.append(gathered)
        
#         for tool_call in gathered.tool_calls:
#             selected_tool = tool_dict[tool_call['name']]
#             tool_msg = selected_tool.invoke(tool_call)  # Invoke the tool
#             print(tool_msg, type(tool_msg))
#             st.session_state.messages.append(tool_msg)
           
#         # Recursively get AI response after tool call
#         for chunk in get_ai_response(st.session_state.messages):    
#             yield chunk


# Function to handle user messages and get AI response
def get_ai_response(messages):

    response = LLM_with_tools.stream(messages)

    gathered = None

    for chunk in response:
        yield chunk

        if gathered is None:
            gathered = chunk
        else:
            gathered += chunk

    # Check whether the LLM requested tool calls
    if gathered and gathered.tool_calls:

        # Save assistant message containing tool calls
        st.session_state.messages.append(gathered)

        for tool_call in gathered.tool_calls:

            tool_name = tool_call['name']
            tool_id = tool_call['id']

            try:
                selected_tool = tool_dict[tool_name]

                # Execute the requested tool
                tool_msg = selected_tool.invoke(tool_call)

                print(tool_msg, type(tool_msg))

                # Save tool response
                st.session_state.messages.append(tool_msg)

            except Exception as e:

                # Even if tool execution fails,
                # send an error response for the tool_call_id
                print(f"Tool execution error: {e}")

                error_msg = ToolMessage(
                    content=f"도구 실행 중 오류가 발생했습니다: {str(e)}",
                    tool_call_id=tool_id,
                    name=tool_name
                )

                st.session_state.messages.append(error_msg)

        # Get the next AI response after tool execution
        for chunk in get_ai_response(st.session_state.messages):
            yield chunk


# Streamlit UI setup
st.title("💬 Langchain Chatbot: GPT-4o-mini")        # Streamlit UI
st.caption("🚀 A Streamlit Chatbot powered by OpenAI")

if st.sidebar.button("대화 초기화"):
    st.session_state.messages = [
        SystemMessage("너는 사용자의 질문에 친절하게 답하는 AI 챗봇이다."),
        AIMessage("How can I help you?")
    ]

if "messages" not in st.session_state:
    st.session_state["messages"] = [
        SystemMessage("너는 사용자의 질문에 친절이 답하는 AI 챗봇이다."),
        AIMessage("How can I help you?")
    ]

# Display messages on the Streamlit screen
for msg in st.session_state.messages:
    if msg.content:
        if isinstance(msg, SystemMessage):
            st.chat_message("system").write(msg.content)
        elif isinstance(msg, AIMessage):
            st.chat_message("assistant").write(msg.content)
        elif isinstance(msg, HumanMessage):
            st.chat_message("user").write(msg.content)
        elif isinstance(msg, ToolMessage):
            st.chat_message("tool").write(msg.content)

if prompt := st.chat_input():      # Handle user input
    st.session_state.messages.append(HumanMessage(prompt))
    st.chat_message("user").write(prompt)

    # Stream the AI response
    response = get_ai_response(st.session_state["messages"])

    result = st.chat_message("assistant").write_stream(response) # Output AI message
    # Append AI message to session state    
    st.session_state["messages"].append(AIMessage(result))          
