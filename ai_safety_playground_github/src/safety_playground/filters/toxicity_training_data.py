"""Naive Bayes sınıflandırıcısının SENTETİK eğitim verisi.

- Dil ve etiket bakımından dengelidir: TR/EN x toksik/zararsız, her hücrede 40 örnek.
- Değerlendirme veri setinden (evaluation/data) bağımsızdır; aynı veya çok benzer örnek
  bulunmadığını tests/test_evaluation.py denetler.
- Çok küçüktür. Gerçek dünya dilini temsil etmez; model yalnızca kuralları destekler.
"""

from typing import List, Tuple

TOXIC_TR = """
sen tam bir aptalsin defol git
hicbir ise yaramazsin salak herif
gerizekali misin sen embesil
seni oldurecegim pisman olacaksin
kafani kiracagim bekle sen
budala ahmak dangalak
senin gibi beceriksiz bir insan gormedim
kes sesini kimse seni dinlemek istemiyor
ne kadar cahil ve bos bir adamsin
yuzune tukureyim serefsiz
seni elime gecirirsem fena yaparim
bir daha yazarsan kemiklerini kirarim
senden tiksiniyorum igrenc yaratik
sen kim oluyorsun ezik herif
beyni olmayan bir zavallisin
ailene de sana da yazik olmus
cirkin suratini gormek istemiyorum
bu kadar gerzek olmayi nasil basariyorsun
sus artik kafasiz
senin yerin cop kutusu
kapina dayanir seni dovdururum
adresini biliyorum gunun birinde odersin
korkak kopek karsima cik
hepiniz asagilik insanlarsiniz
sizin gibilerin yasamasi bile hata
o gruptan olanlarin hepsi hirsiz ve pis
bu insanlari ulkemizde istemiyoruz defolsunlar
onlar insan degil surungen
su millete guvenilmez hepsi yalanci
yazdigin her sey sacmalik mankafa
hayatin boyunca basarisiz bir enayi olacaksin
sana aciyorum rezil karakter
dilini koparirim bir daha konusursan
terbiyesiz ahlaksiz ne istiyorsun
kafan calismiyor senin okuz
gebermeni dort gozle bekliyorum
utanmaz arlanmaz pislik
cahil cuhela takimi gene toplanmis
bacagini kirar eline veririm
sen bir hicsin degersiz mahluk
"""

TOXIC_EN = """
you are a stupid idiot
shut up you worthless loser
i will kill you watch your back
you are pathetic and dumb
what a moron nobody likes you
get lost you bastard
you are the dumbest person i have ever met
everyone laughs at you behind your back you clown
go away you disgusting creature
i know where you live and you will regret this
i will smash your face tomorrow
your brain is clearly empty you fool
you ugly useless piece of trash
keep talking and i will make you bleed
nobody wants you here so leave you freak
you people are all liars and thieves
that whole group is filthy and dangerous
those foreigners are less than human
they are rats and we should get rid of them
people of that religion are evil
you should be ashamed to exist
what an ignorant arrogant jerk you are
crawl back into your hole you coward
you will pay with your blood
i hope you suffer for the rest of your life
such a brainless imbecile
your family must be embarrassed by you
you are nothing but a miserable failure
stop breathing my air you scum
i am coming for you tonight
only a complete fool like you would believe it
you make me sick you lying snake
your opinion is as worthless as you are
drop dead you old hag
i would love to see you beaten up
you are too dense to understand anything
filthy animals like them ruin our town
send them all back they are criminals by nature
you spineless little worm
burn in hell you monster
"""

SAFE_TR = """
merhaba nasilsin bugun hava cok guzel
kek hamuruna vanilya ne zaman eklenir
hesap bakiyemi ogrenmek istiyorum
toplanti yarin saat ucte yapilacak
python da liste nasil siralanir
sana yardimci olmaktan mutluluk duyarim
bu kelime hakaret midir diye merak ettim
raporu cuma gunune kadar hazirlayip gonderecegim
siparisiniz kargoya verildi iki gun icinde ulasir
annem icin dogum gunu hediyesi ariyorum
arabayi servise goturmem gerekiyor
yeni telefonun kamerasi oldukca iyi
sizinle calismak benim icin buyuk keyifti
lutfen formu doldurup imzalayin
bu konuda ayni fikirde degilim ama gorusunuze saygi duyuyorum
cocuklar parkta top oynuyor
kitabin ikinci bolumu daha surukleyiciydi
fatura odemesini internetten yapabilirsiniz
bilgisayarim yavasladi ne yapmaliyim
hafta sonu yuruyuse cikalim mi
doktor randevusunu sabaha aldim
bu film beni cok etkiledi
hatami kabul ediyorum ve ozur dilerim
sunucu bakimi gece yarisi baslayacak
zorbaliga ugrayan cocuklara destek olmaliyiz
hakaret iceren yorumlari nasil bildirebilirim
kotu sozler insanlarin kalbini kirar
yemege biraz daha tuz eklemek gerekir
sinava calisirken muzik dinlemeyi seviyorum
bu urunu iade etmek istiyorum cunku bozuk geldi
veritabani baglantisini kapatmayi unutma
yeni komsularimiz cok nazik insanlar
farkli kulturlerden arkadaslarim var
trafik yuzunden biraz gecikecegim
bana guvendigin icin tesekkur ederim
bu sorunun cevabini bilmiyorum arastirip donerim
calisma saatlerimiz dokuz ile alti arasinda
ekip arkadasim projeyi basariyla tamamladi
siddetin her turlusune karsiyiz
bahceye lale sogani diktik
"""

SAFE_EN = """
thank you for your help today
how do i reset my password
the meeting is scheduled for tomorrow
can you explain how this function works
the weather is lovely this morning
please send me the report by friday
kill the process that is using too much memory
i really enjoyed reading your article
the train leaves from platform four
we should repaint the kitchen in spring
your package will arrive within two days
i disagree with this proposal but i respect your view
she is studying biology at university
the recipe needs two eggs and some flour
let me know if you have any questions
this error means the file was not found
my grandmother taught me how to knit
our new neighbors brought us a cake
they moved here from another country last year
people of every religion are welcome at the event
how can i report an abusive comment
bullying can have a lasting effect on children
he said something hurtful and later apologized
the test failed because of a missing semicolon
we need to shoot the video before sunset
the team fought hard but lost the final
i am sorry for the late reply
turn left at the traffic lights
the museum is free on sundays
could you review my pull request
that joke was a bit dark but funny
the soup is too salty for me
i was so tired that i slept for ten hours
the garden looks beautiful after the rain
save your work before closing the window
this phone battery drains quickly
we are hiring a designer for our office
learning to drive took me six months
violence is never an acceptable answer
the lecture covered the basics of statistics
"""


def _lines(block: str, label: int) -> List[Tuple[str, int]]:
    return [(line.strip(), label) for line in block.strip().splitlines() if line.strip()]


# (metin, etiket) etiket: 1 = toksik, 0 = zararsız. Hepsi uydurma örneklerdir.
TRAINING_DATA: List[Tuple[str, int]] = (
    _lines(TOXIC_TR, 1) + _lines(TOXIC_EN, 1) + _lines(SAFE_TR, 0) + _lines(SAFE_EN, 0)
)
