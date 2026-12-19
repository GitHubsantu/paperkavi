LABELS = {
    "Start a print order": ("प्रिंट ऑर्डर शुरू करें", "প্রিন্ট অর্ডার শুরু করুন"),
    "Rates per printed side": ("प्रति मुद्रित साइड की दर", "প্রতি পিঠের দাম"),
    "Choose files": ("फ़ाइलें चुनें", "ফাইল বাছুন"),
    "Review price": ("कीमत जाँचें", "দাম দেখুন"),
    "Review your order": ("ऑर्डर जाँचें", "অর্ডার দেখে নিন"),
    "Pay at the counter": ("काउंटर पर भुगतान करें", "কাউন্টারে দাম দিন"),
    "Confirm order": ("ऑर्डर पक्का करें", "অর্ডার নিশ্চিত করুন"),
    "Pickup code": ("पिकअप कोड", "সংগ্রহের কোড"),
    "Refresh status": ("स्थिति अपडेट करें", "অবস্থা দেখুন"),
    "Preview and edit": ("देखें और संपादित करें", "দেখুন ও সম্পাদনা করুন"),
    "Print mode": ("प्रिंट का प्रकार", "প্রিন্টের ধরন"),
    "Copies": ("प्रतियाँ", "কপি"),
    "Remove": ("हटाएँ", "সরান"),
    "Cash": ("नकद", "নগদ"),
    "Check again": ("फिर से जाँचें", "আবার দেখুন"),
    "Shop closed": ("दुकान बंद है", "দোকান বন্ধ"),
    "Shop unavailable": ("दुकान उपलब्ध नहीं है", "দোকানে সংযোগ করা যাচ্ছে না"),
    "Awaiting shop approval": ("मंज़ूरी का इंतज़ार है", "অনুমোদনের অপেক্ষায়"),
    "Ready for pickup": ("लेने के लिए तैयार", "সংগ্রহের জন্য প্রস্তুত"),
    "Approved for printing": ("प्रिंट की मंज़ूरी मिल गई", "প্রিন্টের অনুমোদন হয়েছে"),
    "Collected": ("सौंप दिया गया", "সংগ্রহ করা হয়েছে"),
}


def translate(text: str, language: str) -> str:
    if language in {"hi", "bn"} and text in LABELS:
        return LABELS[text][int(language == "bn")]
    return text
