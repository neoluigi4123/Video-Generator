import datetime
import json

from ollama import Client
from ollama._types import ResponseError

from web_search import browse
import tts
import configuration
from transcribe_stamps import transcribe_words
from video_handler import make_portrait_video

DEFAULT_MODEL = configuration.default_model

logs = []

ollama_client = Client(
    host=configuration.link
)

browser_tool = {
    'type': 'function',
    'function': {
        'name': 'browse',
        'description': 'Get online information',
        'parameters': {
            'type': 'object',
            'properties': {
                'query': {
                    'type': 'string',
                    'description': 'The browse query or a direct link.'
                }
            },
            'required': ['query']
        }
    }
}

bool = {
    'type': 'function',
    'function': {
        'name': 'bool',
        'description': 'return a bool',
        'parameters': {
            'type': 'object',
            'properties': {
                'bool': {
                    'type': 'bool',
                    'description': 'True or False'
                },
            },
            'required': ['bool']
        }
    }
}

def get_tool_call(tool_call) -> str:
    """Run the proper tool called and output its result.

    Args:
        tool_call (dict): The tool call structure from the model.

    Returns:
        str: The result of the tool call.
    """
    tool_name = tool_call['function'].get('name')

    if tool_name == 'browse':
        query = tool_call['function']['arguments'].get('query')
        result = browse(str(query))
        return(str(result))

    else:
        error_msg = f"Unknown tool type: {tool_name}"
        return(error_msg, 'tool')

class Agent:
    name = None # Name of the agent
    model_name = None
    temperature = 0.7 # Value between 0 and 1
    system_prompt = None
    context = None

    def __init__(self, agent_name: str, model_name: str, temperature: float, system_prompt: str):
        """
        Initialize the agent with a name, model, temperature, and system prompt.
        
        Args:
            agent_name (str): The name of the agent.
            model_name (str): The name of the LLM model to use.
            temperature (float): The temperature setting for the model (0 to 1).
            system_prompt (str): The initial system prompt to set the context.
        """
        self.name = agent_name
        self.model_name = model_name
        self.temperature = temperature

        self.context = []

        self.system_prompt = system_prompt
        self.add_message(system_prompt, role='system')

    def add_message(self, message: str, role: str = 'user'):
        self.context.append({'role': role, 'content': message})

        try:
            with open(f"{self.name}_log.json", "w") as f:
                json.dump(self.context, f, indent=4)

        except Exception as e:
            print(f"Error saving log: {e}")

    def generate_text(self, content: str, role: str = 'user', num_retry_fail: int = 5, tool: list = None) -> str:
        """Generate a reply from the LLM with tool calling always enabled.

        Args:
            content (str): The prompt given to the model.
            role (str, optional): The role to label the message with. Defaults to 'user'.
            num_retry_fail (int, optional): Number of retries on failure. Defaults to 5.
            tool (list): List of tools to enable for the model.

        Returns:
            str: The generated reply from the model.
        """

        self.add_message(content, role=role)

        retry = 0
        generate = True
        while generate and retry <= num_retry_fail:
            try:
                response = ollama_client.chat(
                    model=self.model_name,
                    messages=self.context,
                    tools=tool if tool is not None else [],
                    think=True,
                    stream=False,
                )
                
                if response['message']['thinking']:
                    print(f"Thinking: {response['message']['thinking']}")

                if response['message'].get('content'):
                    reply = response['message']['content']
                    self.add_message(reply, role='assistant')
                    generate = False

                elif 'tool_calls' in response['message']:
                    generate = True

                    for tool_call in response['message']['tool_calls']:

                        bool = tool_call['function']['arguments'].get('bool')
                        if bool:
                            return(bool)
                        else:
                            result = get_tool_call(tool_call)

                            self.add_message(result, role='tool')

            except ResponseError as e:
                retry += 1
                if retry > num_retry_fail:
                    raise e
                
        return reply

if __name__ == "__main__":

    valid = None

    news_information = {
        "title": None,
        "description": None,
        "tags": None,
        "directive": None,
        "script": None,
        "voice": None,
    }

    current_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    director = Agent(
        agent_name="Director",
        model_name=DEFAULT_MODEL,
        temperature=0.9,
        system_prompt=f"The current date and time is: {current_time}. You are a news articles director. Your goal is to find a topic for an article. Use tools to get recent topic to talk about. Do not provide a script (that is the writter's job). just provide a directive for the team to follow. Do not mention links in your directive, but you can tell which sources you used."
    )

    writter = Agent(
        agent_name="writter",
        model_name=DEFAULT_MODEL,
        temperature=0.5,
        system_prompt="You are a news articles writter. Your goal is to write engaging script following the prompt given by the director. You should provide the script as is, without any additional commentary. Don't mention the director or the sources used. Do not include any additional information outside of the script in brackets: () or [] or {}. Do not use markdown."
    )

    prompt = input("Enter a prompt for the video (leave empty for automated process): ")

    if prompt == "":
        prompt = "Generate an article about latest news"

    # Generate the directive for the video
    news_information['directive'] = director.generate_text(prompt, tool=[browser_tool])
    print("directive done")

    while valid != True:
        # Generate the script for the video
        news_information['script'] = writter.generate_text(news_information['directive'])

        # Verify the script
        verifier = director.generate_text(f"{news_information['script']}\n---\nPlease provide feedbacks and agree or disagree if the script doesn't follow the given directive. Provide the tool call Bool when your done by providing `True`.", tool=[bool])
        valid = verifier
    print("script done")
    
    # Generate the audio for the script
    news_information['voice'] = tts.generate(str(news_information['script']))
    print("audio done")

    subtitle = transcribe_words(news_information['voice'])
    print("subtitle done")

    make_portrait_video("gameplay.mp4", news_information['voice'], "output.mp4", subtitle)
    print("video rendered")

    print("final video can be found as 'output.mp4'!")