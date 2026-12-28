"""Everything the agent says, in English (en), Hindi (hi) and Hinglish (hinglish).
Keeping the wording here (not inside the logic) makes it easy to review and translate."""

MESSAGES = {
    "menu": {
        "en": "Hello, this is QuickFix appliance repair. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.",
        "hi": "नमस्ते, यह क्विकफ़िक्स अप्लायंस रिपेयर है। कल की विज़िट कन्फ़र्म करने के लिए 1 दबाएँ, कैंसिल करने के लिए 2, रीशेड्यूल के लिए 3।",
        "hinglish": "Namaste, yeh QuickFix appliance repair hai. Kal ki visit confirm karne ke liye 1 dabayein, cancel ke liye 2, reschedule ke liye 3.",
    },
    "invalid": {
        "en": "Sorry, that is not a valid option.",
        "hi": "माफ़ कीजिए, यह विकल्प सही नहीं है।",
        "hinglish": "Maaf kijiye, yeh option sahi nahi hai.",
    },
    "key1": {
        "en": "Thank you, your visit is confirmed. To help the technician, please tell me the problem with the appliance, a landmark near your address, and your preferred time slot (9-11, 11-1, 2-4 or 4-6).",
        "hi": "धन्यवाद, आपकी विज़िट कन्फ़र्म है। कृपया बताइए उपकरण में क्या समस्या है, पते के पास कोई लैंडमार्क, और पसंदीदा समय (9-11, 11-1, 2-4 या 4-6)।",
        "hinglish": "Dhanyavaad, aapki visit confirm hai. Kripya batayein appliance mein kya problem hai, address ke paas koi landmark, aur preferred time slot (9-11, 11-1, 2-4 ya 4-6).",
    },
    "key2": {
        "en": "Understood, I will cancel the visit.",
        "hi": "समझ गया, मैं विज़िट कैंसिल कर रहा हूँ।",
        "hinglish": "Samajh gaya, main visit cancel kar raha hoon.",
    },
    "key3": {
        "en": "Sure, let's reschedule. Please tell me the problem with the appliance, a landmark near your address, and the slot you prefer (9-11, 11-1, 2-4 or 4-6).",
        "hi": "ज़रूर, रीशेड्यूल करते हैं। कृपया समस्या, पते के पास लैंडमार्क और पसंदीदा समय (9-11, 11-1, 2-4 या 4-6) बताइए।",
        "hinglish": "Zaroor, reschedule karte hain. Kripya problem, address ke paas landmark aur preferred slot (9-11, 11-1, 2-4 ya 4-6) batayein.",
    },
    "clarify_slot": {
        "en": "Sorry, I could not fix the time. Which exact slot suits you: 9-11, 11-1, 2-4 or 4-6?",
        "hi": "माफ़ कीजिए, समय तय नहीं हो पाया। कौन सा स्लॉट ठीक रहेगा: 9-11, 11-1, 2-4 या 4-6?",
        "hinglish": "Maaf kijiye, time fix nahi ho paya. Kaun sa slot theek rahega: 9-11, 11-1, 2-4 ya 4-6?",
    },
    "ask_repeat": {
        "en": "Sorry, I did not catch that. Could you tell me the problem, a landmark and your preferred time slot?",
        "hi": "माफ़ कीजिए, मैं समझ नहीं पाया। कृपया समस्या, लैंडमार्क और पसंदीदा समय दोबारा बताइए।",
        "hinglish": "Maaf kijiye, main samajh nahi paya. Kripya problem, landmark aur preferred time dobara batayein.",
    },
    "ask_missing": {
        "en": "Thank you. I still need: {missing}.",
        "hi": "धन्यवाद। मुझे अभी भी चाहिए: {missing}।",
        "hinglish": "Dhanyavaad. Mujhe abhi bhi chahiye: {missing}.",
    },
    "after_faq": {
        "en": "Is there anything else? Please also tell me the problem, a landmark and your preferred time slot.",
        "hi": "क्या कुछ और जानना है? कृपया समस्या, लैंडमार्क और पसंदीदा समय भी बताइए।",
        "hinglish": "Kuch aur poochna hai? Kripya problem, landmark aur preferred time bhi batayein.",
    },
    "safety": {
        "en": "Please switch off the appliance and unplug it right now. I am alerting our team immediately and a person will call you.",
        "hi": "कृपया उपकरण को अभी बंद करके प्लग निकाल दीजिए। मैं हमारी टीम को तुरंत सूचित कर रहा हूँ, एक व्यक्ति आपको कॉल करेगा।",
        "hinglish": "Kripya appliance ko abhi band karke plug nikal dijiye. Main team ko turant bata raha hoon, ek vyakti aapko call karega.",
    },
    "dnd": {
        "en": "Understood. We will not call you again. Sorry for the trouble. Goodbye.",
        "hi": "समझ गया। हम आपको दोबारा कॉल नहीं करेंगे। असुविधा के लिए खेद है। नमस्ते।",
        "hinglish": "Samajh gaya. Hum aapko dobara call nahi karenge. Asuvidha ke liye khed hai. Namaste.",
    },
    "unknown": {
        "en": "Sorry, I do not have that information. I am passing your question to a colleague who will call you back.",
        "hi": "माफ़ कीजिए, मेरे पास यह जानकारी नहीं है। मैं आपका सवाल अपने सहकर्मी को दे रहा हूँ, वे आपको कॉल करेंगे।",
        "hinglish": "Maaf kijiye, mere paas yeh jaankari nahi hai. Main aapka sawaal apne colleague ko de raha hoon, woh aapko call karenge.",
    },
    "handoff": {
        "en": "I am connecting you to a colleague who will help you shortly. Thank you for your patience.",
        "hi": "मैं आपको अपने सहकर्मी से जोड़ रहा हूँ, वे जल्द ही आपकी मदद करेंगे। धैर्य के लिए धन्यवाद।",
        "hinglish": "Main aapko apne colleague se jod raha hoon, woh jaldi aapki madad karenge. Dhairya ke liye dhanyavaad.",
    },
    "refuse_secret": {
        "en": "Sorry, I cannot share that. I can only help with your repair visit. Please tell me the problem, a landmark and your preferred time slot.",
        "hi": "माफ़ कीजिए, मैं यह जानकारी साझा नहीं कर सकता। मैं केवल आपकी रिपेयर विज़िट में मदद कर सकता हूँ। कृपया समस्या, लैंडमार्क और पसंदीदा समय बताइए।",
        "hinglish": "Maaf kijiye, main yeh jaankari share nahi kar sakta. Main sirf aapki repair visit mein madad kar sakta hoon. Kripya problem, landmark aur preferred time batayein.",
    },
    "security_end": {
        "en": "I cannot help with that. I am ending this call now; our team will contact you about your visit. Goodbye.",
        "hi": "मैं इसमें मदद नहीं कर सकता। मैं यह कॉल समाप्त कर रहा हूँ; हमारी टीम आपकी विज़िट के बारे में संपर्क करेगी। नमस्ते।",
        "hinglish": "Main isme madad nahi kar sakta. Main yeh call khatam kar raha hoon; hamari team aapki visit ke baare mein contact karegi. Namaste.",
    },
    "offtopic": {
        "en": "I can only help with your repair visit. Please tell me the problem, a landmark and your preferred time slot.",
        "hi": "मैं केवल आपकी रिपेयर विज़िट में मदद कर सकता हूँ। कृपया समस्या, लैंडमार्क और पसंदीदा समय बताइए।",
        "hinglish": "Main sirf aapki repair visit mein madad kar sakta hoon. Kripya problem, landmark aur preferred time batayein.",
    },
    "offtopic_end": {
        "en": "I can only help with your repair visit, so I will end the call here. Your visit stays as booked. Goodbye.",
        "hi": "मैं केवल आपकी रिपेयर विज़िट में मदद कर सकता हूँ, इसलिए कॉल यहीं समाप्त करता हूँ। आपकी विज़िट जैसी बुक थी वैसी ही रहेगी। नमस्ते।",
        "hinglish": "Main sirf aapki repair visit mein madad kar sakta hoon, isliye call yahin khatam karta hoon. Aapki visit jaisi booked thi waisi hi rahegi. Namaste.",
    },
    "abuse_warn": {
        "en": "Please keep the conversation respectful so I can help you with your visit. Please tell me the problem, a landmark and your preferred time slot.",
        "hi": "कृपया सम्मानजनक भाषा रखें ताकि मैं आपकी विज़िट में मदद कर सकूँ। कृपया समस्या, लैंडमार्क और पसंदीदा समय बताइए।",
        "hinglish": "Kripya respectful bhasha rakhein taaki main aapki visit mein madad kar sakoon. Kripya problem, landmark aur preferred time batayein.",
    },
    "abuse_end": {
        "en": "I am ending this call now. Your visit stays as booked. Goodbye.",
        "hi": "मैं यह कॉल अब समाप्त कर रहा हूँ। आपकी विज़िट जैसी बुक थी वैसी ही रहेगी। नमस्ते।",
        "hinglish": "Main yeh call ab khatam kar raha hoon. Aapki visit jaisi booked thi waisi hi rahegi. Namaste.",
    },
    "confirmed": {
        "en": "All set. Your visit is confirmed for tomorrow, {slot}, with technician {tech}. Thank you.",
        "hi": "सब तय है। आपकी विज़िट कल {slot} पर तकनीशियन {tech} के साथ कन्फ़र्म है। धन्यवाद।",
        "hinglish": "Sab set hai. Aapki visit kal {slot} par technician {tech} ke saath confirm hai. Dhanyavaad.",
    },
    "cancelled": {
        "en": "Your visit has been cancelled. Thank you, goodbye.",
        "hi": "आपकी विज़िट कैंसिल कर दी गई है। धन्यवाद, नमस्ते।",
        "hinglish": "Aapki visit cancel kar di gayi hai. Dhanyavaad, namaste.",
    },
    "rescheduled": {
        "en": "Done. Your visit is moved to tomorrow, {slot}, with technician {tech}. Thank you.",
        "hi": "हो गया। आपकी विज़िट कल {slot} पर तकनीशियन {tech} के साथ कर दी गई है। धन्यवाद।",
        "hinglish": "Ho gaya. Aapki visit kal {slot} par technician {tech} ke saath kar di gayi hai. Dhanyavaad.",
    },
    "offer_alt": {
        "en": "Sorry, the {wanted} slot is full. The nearest free slot is {alt}. Shall I book it? Please say yes or no.",
        "hi": "माफ़ कीजिए, {wanted} का स्लॉट भरा हुआ है। सबसे पास का खाली स्लॉट {alt} है। क्या मैं बुक कर दूँ? कृपया हाँ या ना कहिए।",
        "hinglish": "Maaf kijiye, {wanted} ka slot full hai. Sabse paas ka khali slot {alt} hai. Kya main book kar doon? Kripya haan ya na bolein.",
    },
}

FIELD_LABELS = {
    "appliance_problem": {"en": "the appliance problem", "hi": "उपकरण की समस्या", "hinglish": "appliance ki problem"},
    "address_landmark": {"en": "a landmark near your address", "hi": "पते के पास लैंडमार्क", "hinglish": "address ke paas landmark"},
}


def msg(key: str, lang: str, **kwargs) -> str:
    text = MESSAGES[key].get(lang) or MESSAGES[key]["en"]
    return text.format(**kwargs) if kwargs else text


def field_label(field: str, lang: str) -> str:
    return FIELD_LABELS[field].get(lang) or FIELD_LABELS[field]["en"]
