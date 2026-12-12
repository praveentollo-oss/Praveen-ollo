import json
import os
import ssl
import certifi
import threading
import urllib.parse
import urllib.request

from kivy.app import App
from kivy.clock import Clock
from kivy.lang import Builder
from kivy.properties import StringProperty
from kivy.uix.boxlayout import BoxLayout

KV = '''
<Root>:
    orientation: 'vertical'
    padding: '14dp'
    spacing: '10dp'
    canvas.before:
        Color:
            rgba: .035, .055, .11, 1
        Rectangle:
            pos: self.pos
            size: self.size
    Label:
        text: '[b]J.A.R.V.I.S[/b]  •  MOBILE AI'
        markup: True
        size_hint_y: None
        height: '48dp'
        color: .35, .86, 1, 1
        font_size: '21sp'
    Label:
        text: 'Voice assistant prototype — Gemini powered'
        size_hint_y: None
        height: '28dp'
        color: .7, .78, .9, 1
        font_size: '13sp'
    ScrollView:
        do_scroll_x: False
        Label:
            id: conversation
            text: root.chat_text
            markup: False
            size_hint_y: None
            height: self.texture_size[1] + dp(28)
            text_size: self.width - dp(20), None
            valign: 'top'
            halign: 'left'
            padding: '10dp', '10dp'
            color: .92, .95, 1, 1
    TextInput:
        id: prompt
        hint_text: 'Ask JARVIS something...'
        multiline: True
        size_hint_y: None
        height: '86dp'
        padding: '12dp'
        background_color: .1, .14, .22, 1
        foreground_color: 1, 1, 1, 1
        cursor_color: .35, .86, 1, 1
    BoxLayout:
        size_hint_y: None
        height: '48dp'
        spacing: '8dp'
        TextInput:
            id: api_key
            hint_text: 'Enter Gemini API Key'
            password: True
            multiline: False
            size_hint_x: .75
        Button:
            text: 'Save Key'
            size_hint_x: .25
            on_release: root.save_api_key()
    BoxLayout:
        size_hint_y: None
        height: '52dp'
        spacing: '8dp'
        Button:
            text: '🎙 Speak'
            on_release: root.listen()
            background_color: .12, .48, .65, 1
        Button:
            text: 'Send'
            on_release: root.send_message()
            background_color: .25, .32, .82, 1
'''

class Root(BoxLayout):
    chat_text = StringProperty('JARVIS: Hello! I am ready. Type a message or tap Speak.')
    history = []

    def save_api_key(self):
        key = self.ids.api_key.text.strip()
        if not key:
            self.chat_text += '\\nJARVIS: Please enter your API key.'
            return
        app = App.get_running_app()
        try:
            path = os.path.join(app.user_data_dir, 'gemini_api_key.txt')
            with open(path, 'w') as f:
                f.write(key)
            app.gemini_key = key
            self.chat_text += '\\nJARVIS: API key saved successfully.'
            self.ids.api_key.text = ''
        except Exception as exc:
            self.chat_text += '\\nJARVIS: Could not save API key: ' + str(exc)

    def send_message(self):
        message = self.ids.prompt.text.strip()
        if not message:
            return
        self.ids.prompt.text = ''
        self.chat_text += f'\n\nYOU: {message}\n\nJARVIS: Thinking...'
        self._ask_gemini(message)

    def _ask_gemini(self, message):
        threading.Thread(target=self._request_gemini, args=(message,), daemon=True).start()

    def _request_gemini(self, message):
        key = App.get_running_app().gemini_key
        if not key:
            answer = 'Gemini API key is missing. Add GEMINI_API_KEY in the app settings/environment.'
        else:
            try:
                url = ('https://generativelanguage.googleapis.com/v1beta/models/'
                       'gemini-3.8-flash:generateContent?key=' + urllib.parse.quote(key))
                body = {
                    'system_instruction': {'parts': [{'text': 'You are JARVIS, a helpful personal assistant. Reply in the same language as the user. Be concise.'}]},
                    'contents': [{'role': 'user', 'parts': [{'text': message}]}],
                    'generationConfig': {'temperature': 0.7, 'maxOutputTokens': 700}
                }
                request = urllib.request.Request(url, data=json.dumps(body).encode(), headers={'Content-Type': 'application/json', 'Connection': 'close'}, method='POST')
                with urllib.request.urlopen(request, timeout=45, context=ssl.create_default_context(cafile=certifi.where())) as response:
                    data = json.loads(response.read().decode())
                answer = data['candidates'][0]['content']['parts'][0]['text']
            except Exception as exc:
                answer = 'Could not reach Gemini: ' + str(exc)
        Clock.schedule_once(lambda _dt: self._show_answer(answer), 0)

    def _show_answer(self, answer):
        self.chat_text = self.chat_text.rsplit('JARVIS: Thinking...', 1)[0] + 'JARVIS: ' + answer
        try:
            from plyer import tts
            tts.speak(answer)
        except Exception:
            pass

    def listen(self):
        try:
            from jnius import autoclass
            PythonActivity = autoclass('org.kivy.android.PythonActivity')
            Intent = autoclass('android.content.Intent')
            RecognizerIntent = autoclass('android.speech.RecognizerIntent')
            intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            intent.putExtra(RecognizerIntent.EXTRA_PROMPT, 'Speak to JARVIS')
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, 'ta-IN')
            activity = PythonActivity.mActivity
            activity.startActivityForResult(intent, 707)
            activity.bind(on_activity_result=self._speech_result)
        except Exception as exc:
            self.chat_text += '\n\nMic error: ' + str(exc) + '\n(Voice input works in the Android APK.)'

    def _speech_result(self, request_code, result_code, data):
        if request_code != 707 or data is None:
            return
        try:
            Activity = __import__('jnius').autoclass('org.kivy.android.PythonActivity')
            result = data.getStringArrayListExtra('android.speech.extra.RESULTS')
            if result and result.size() > 0:
                text = str(result.get(0))
                self.ids.prompt.text = text
                self.send_message()
        except Exception as exc:
            self.chat_text += '\n\nSpeech result error: ' + str(exc)

class JarvisApp(App):
    title = 'JARVIS Mobile'
    gemini_key = ''

    def build(self):
        self.gemini_key = os.environ.get('GEMINI_API_KEY', '')
        if not self.gemini_key:
            try:
                path = os.path.join(self.user_data_dir, 'gemini_api_key.txt')
                with open(path, 'r') as f:
                    self.gemini_key = f.read().strip()
            except Exception:
                self.gemini_key = ''

        Builder.load_string(KV)
        return Root()

JarvisApp().run()
