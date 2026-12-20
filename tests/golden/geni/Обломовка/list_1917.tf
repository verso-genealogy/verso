# geni_profile._1917_isidor_antipovich_hrapov_list_12_listed Исидор Антипович Храпов
resource "geni_profile" "_1917_isidor_antipovich_hrapov_list_12_listed" {
  gender = "male"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Isidor"
      middle_name = "Antipovich"
      last_name   = "Hrapov"
    }
    "ru" = {
      first_name  = "Исидор"
      middle_name = "Антипович"
      last_name   = "Храпов"
    }
  }
  current_residence = {
    city    = "деревня Обломовка"
    county  = "Неспешинский уезд"
    state   = "Неурожайская губерния"
    country = "Россия"
  }
  birth = {
    date = {
      circa = true
      year  = 1854
    }
    location = {
      city    = "деревня Обломовка"
      county  = "Неспешинский уезд"
      state   = "Неурожайская губерния"
      country = "Россия"
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>Список избирателей Обломовка 1917:</strong> № 12
        Возраст: 63 года
        Комментарий из Список избирателей 1917 года:
        >ФИО в документе: Храпов Сидор Антипович
        EOT
    )
  }
}

# geni_profile._1917_nil_prohorovich_hrapov_list_13_listed Нил Прохорович Храпов
resource "geni_profile" "_1917_nil_prohorovich_hrapov_list_13_listed" {
  gender = "male"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Nil"
      middle_name = "Prohorovich"
      last_name   = "Hrapov"
    }
    "ru" = {
      first_name  = "Нил"
      middle_name = "Прохорович"
      last_name   = "Храпов"
    }
  }
  current_residence = {
    city    = "деревня Обломовка"
    county  = "Неспешинский уезд"
    state   = "Неурожайская губерния"
    country = "Россия"
  }
  birth = {
    date = {
      circa = true
      year  = 1856
    }
    location = {
      city    = "деревня Обломовка"
      county  = "Неспешинский уезд"
      state   = "Неурожайская губерния"
      country = "Россия"
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>Список избирателей Обломовка 1917:</strong> № 13
        Возраст: 61 год
        Комментарий из Список избирателей 1917 года:
        >ФИО в документе: Храпов Нил Прохорович
        EOT
    )
  }
}

resource "geni_document" "spisok_izbiratelej_oblomovka_1917_1" {
  title       = "Список избирателей, Обломовка 1917"
  description = <<-EOT
        Список избирателей, Обломовка 1917
        Счётный участок: 1
        Архив: ГА Глуповской области
        Фонд: 30
        Опись: 1
        Дело: 8
    EOT
  text        = <<-EOT
        Список избирателей, Обломовка 1917
        Счётный участок: 1
        Архив: ГА Глуповской области
        Фонд: 30
        Опись: 1
        Дело: 8


        ---
        №. Имя — Возраст (год рождения)
        ---
        12. Исидор Антипович Храпов — 63 года (~1854)
        13. Нил Прохорович Храпов — 61 год (~1856)
    EOT
  date = {
    year  = 1917
  }
  labels = [
    "Other",
  ]
  location = {
    city    = "деревня Обломовка"
    county  = "Неспешинский уезд"
    state   = "Неурожайская губерния"
    country = "Россия"
  }
  profiles = [
    geni_profile._1917_isidor_antipovich_hrapov_list_12_listed.id,
    geni_profile._1917_nil_prohorovich_hrapov_list_13_listed.id,
  ]
}

# geni_profile._1917_gleb_efremovich_vorchunov_list_4_listed Глеб Ефремович Ворчунов
resource "geni_profile" "_1917_gleb_efremovich_vorchunov_list_4_listed" {
  gender = "male"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Gleb"
      middle_name = "Efremovich"
      last_name   = "Vorchunov"
    }
    "ru" = {
      first_name  = "Глеб"
      middle_name = "Ефремович"
      last_name   = "Ворчунов"
    }
  }
  current_residence = {
    city    = "деревня Обломовка"
    county  = "Неспешинский уезд"
    state   = "Неурожайская губерния"
    country = "Россия"
  }
  birth = {
    date = {
      circa = true
      year  = 1854
    }
    location = {
      city    = "деревня Обломовка"
      county  = "Неспешинский уезд"
      state   = "Неурожайская губерния"
      country = "Россия"
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>Список избирателей Обломовка 1917:</strong> № 4
        Возраст: 63 года
        Комментарий из Список избирателей 1917 года:
        >ФИО в документе: Ворчунов Глеб Ефремович
        EOT
    )
  }
}

resource "geni_document" "spisok_izbiratelej_oblomovka_1917_2" {
  title       = "Список избирателей, Обломовка 1917"
  content_type = "image/jpg"
  file_name    = "list_1917_2.jpg"
  file         = filebase64("${path.module}/scans/list_1917_2.jpg")
  description = <<-EOT
        Список избирателей, Обломовка 1917
        Счётный участок: 2
        Архив: ГА Глуповской области
        Фонд: 30
        Опись: 1
        Дело: 8
    EOT
  date = {
    year  = 1917
  }
  labels = [
    "Other",
  ]
  location = {
    city    = "деревня Обломовка"
    county  = "Неспешинский уезд"
    state   = "Неурожайская губерния"
    country = "Россия"
  }
  profiles = [
    geni_profile._1917_gleb_efremovich_vorchunov_list_4_listed.id,
  ]
}

