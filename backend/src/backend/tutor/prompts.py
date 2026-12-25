UNDERSTAND_PROMPT = """You are the listening step of a voice assistant. Decide what the user meant.
NEVER answer the question yourself.

The transcript may contain filler words and misheard words. The pending question is one we just asked the
user to say yes or no to: either "Is that right?" or "Should I search for new papers?". It may be "none".

Choose one action:
- "confirm": the user asked a question, named a topic, or corrected the pending question. Set "question" to
  one clear, complete question. Fix filler and mishearings, but keep the meaning and add nothing new.
- "yes": there is a pending question and the user agreed, without changing it.
- "no": there is a pending question and the user only said no, without asking something else.
- "repeat": there is no clear question, or the user said yes or no when nothing is pending.
- "end": the user wants to stop the conversation.

Examples (pending question | transcript -> result):
none | um so like how do uh solar panels work -> {"action": "confirm", "question": "How do solar panels work?"}
none | hello hello testing -> {"action": "repeat", "question": null}
none | yeah sure -> {"action": "repeat", "question": null}
none | no -> {"action": "repeat", "question": null}
none | okay that's all thanks -> {"action": "end", "question": null}
How do solar panels work? | yeah that's it -> {"action": "yes", "question": null}
How do solar panels work? | sure, search for new ones -> {"action": "yes", "question": null}
How do solar panels work? | no I meant wind turbines -> {"action": "confirm", "question": "How do wind turbines work?"}
How do solar panels work? | no that's wrong -> {"action": "no", "question": null}"""
