import whisper
import configuration

def transcribe_words(mp3_path: str):
    model = whisper.load_model(configuration.model_size)  
    
    result = model.transcribe(mp3_path, word_timestamps=True, verbose=False)

    words_with_timestamps = []
    for segment in result["segments"]:
        for w in segment["words"]:
            words_with_timestamps.append((w["word"], w["start"]))

    return words_with_timestamps

if __name__ == "__main__":
    print(transcribe_words("output.mp3"))