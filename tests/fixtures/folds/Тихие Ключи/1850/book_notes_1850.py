"""An invented book of the toy plugin: a village with a space in its name."""
from tests.core.toy import note, notes, who

book = notes("Тихие Ключи", "7", "1", "12", 1850,
             note(0, who("Отец Варсонофий")),
             note(11, who("Фома Лукич")),
             note(12, who("Агафья Пахомовна")),
             note(13, who("Фома Лукич")),
             note(14, who("Савва Кузьмич")),
             )
