from elevenlabs.client import ElevenLabs
import configuration

client = ElevenLabs(
    base_url="https://api.elevenlabs.io",
    api_key=configuration.elevenlabs_token,
)

def generate(msg: str, filename="output.mp3") -> str:
    # Generate audio stream
    response = client.text_to_speech.convert(
        text=msg,
        voice_id=configuration.voice,
        output_format="mp3_44100_128"
    )

    # Save to file
    with open(filename, "wb") as f:
        for chunk in response:
            f.write(chunk)

    # Return the path
    return filename