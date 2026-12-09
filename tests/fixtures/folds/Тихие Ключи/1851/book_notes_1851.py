"""An invented book of the toy plugin, the next year."""
from tests.core.toy import note, notes, who

book = notes("Тихие Ключи", "7", "1", "12", 1851,
             note(5, who("Фома Лукич")),
             note(6, who("Агафья Пахомовна"), reviewed=False),
             reviewed=True)
