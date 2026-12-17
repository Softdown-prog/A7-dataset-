import os
import tempfile
import unittest
from unittest.mock import patch
from a7_dataset.panel import create_app


class ChatTest(unittest.TestCase):
    def test_public_chat_and_protected_admin(self):
        token = "x"*24
        headers = {"Authorization": "Bearer " + token}
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {"A7_CHAT_CHECKPOINT": ""}):
            app = create_app(root, token).test_client()
            self.assertIn(b"Chat A7", app.get("/").data)
            self.assertEqual(app.get("/chat").status_code, 200)
            self.assertEqual(app.post("/api/v1/model-chat", json={"prompt":"oi"}).status_code, 503)
            self.assertEqual(app.get("/api/v1/capabilities").status_code, 401)
            self.assertEqual(app.get("/api/v1/capabilities", headers=headers).status_code, 200)
            self.assertEqual(app.post("/api/v1/run-next",json={"confirm":True}).status_code, 401)
            self.assertEqual(app.get("/api/v1/model-chat").status_code, 401)
            class Fake:
                def reply(self, prompt):
                    return {"text": prompt+"!", "step": 100, "dropped_context_tokens": 0}
            app = create_app(root, token, model_chat=Fake()).test_client()
            page = app.get("/chat", environ_overrides={"SCRIPT_NAME":"/forge"})
            self.assertIn(b'action="/forge/api/v1/model-chat"', page.data)
            with app.get("/model-chat.js") as asset:
                self.assertEqual(asset.status_code, 200)
            self.assertNotIn(b"chat-token", page.data)
            self.assertEqual(app.post("/api/v1/model-chat", json={"prompt":"oi"}).json["text"], "oi!")
            self.assertEqual(app.post("/api/v1/model-chat", json={"prompt":"x"*2048}).status_code, 413)
            self.assertEqual(app.post("/api/v1/model-chat", json={"prompt":"é"*129}, headers=headers).status_code, 400)
            self.assertEqual(app.post("/api/v1/model-chat", json={"prompt":"oi"}, headers={"Origin":"https://other.invalid"}).status_code, 403)


    def test_model_chat_concurrency_and_cooldown(self):
        from a7_dataset.model_chat import ChatBusy, ModelChat
        chat = ModelChat("/missing", "0"*64)
        chat._lock.acquire()
        try:
            with self.assertRaises(ChatBusy):
                chat.reply("oi")
        finally:
            chat._lock.release()
        chat._next_request = float("inf")
        with self.assertRaises(ChatBusy):
            chat.reply("oi")
        self.assertFalse(chat._lock.locked())
