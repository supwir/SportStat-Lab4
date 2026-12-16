"""Information and consent documents for a learning prototype.

IMPORTANT: operator identity must be filled out and legal review completed before launch.
An ordinary UI checkbox does not substitute for legally required signed consent
for special categories of personal data (Federal Law 152-FZ, Article 10).
"""
import hashlib
import os
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

CONSENT_VERSION = '2026-12-17.1'
POLICY_VERSION = '2026-12-17.1'


def operator_details():
    return {
        'name': os.getenv('PD_OPERATOR_NAME', 'НЕ УКАЗАН: учебный прототип'),
        'address': os.getenv('PD_OPERATOR_ADDRESS', 'НЕ УКАЗАН: учебный прототип'),
        'email': os.getenv('PD_OPERATOR_EMAIL', 'НЕ УКАЗАН: учебный прототип'),
    }


def documents():
    op = operator_details()
    intro = f"Оператор: {op['name']}. Адрес: {op['address']}. Контакт для обращений: {op['email']}."
    policy = f"""ПОЛИТИКА ОБРАБОТКИ ПЕРСОНАЛЬНЫХ ДАННЫХ SportStat
Редакция {POLICY_VERSION}

{intro}

1. Цель: регистрация, вход, ведение личного спортивного дневника, отображение статистики, обеспечение безопасности, исполнение запросов пользователя на удаление данных.
2. Состав: имя, email, хеш пароля, выбранная роль, сведения о тренировках и соревнованиях, введённые пользователем. Дополнительные измерения (рост, вес, пульс) — только при отдельном разрешении и наличии законного основания.
3. Действия: сбор, запись, систематизация, хранение, уточнение, использование, ограничение доступа и удаление. Для технической работы применяется PostgreSQL. Пароль в открытом виде не сохраняется.
4. Доступ: личный дневник виден владельцу; тренер не получает автоматического доступа к чужим записям. Административный доступ ограничивается полномочиями.
5. Передача третьим лицам и публикация профиля в этой версии выключены. Подключение внешних трекеров требует отдельного описания и настройки.
6. Срок обработки: до удаления аккаунта, достижения цели обработки или отзыва согласия, с учётом обязательных законных сроков хранения. Пользователь вправе запросить сведения, исправление, ограничение и удаление данных, а также отозвать согласие по контакту оператора.
7. Для сетевого размещения необходимо определить оператора, уведомление Роскомнадзора (при отсутствии исключений), применимое место хранения, защиту сервера, резервное копирование и порядок реагирования на инциденты.

Этот текст — шаблон для учебного проекта, не готовая юридическая политика реального оператора."""
    basic = f"""СОГЛАСИЕ НА ОБРАБОТКУ ПЕРСОНАЛЬНЫХ ДАННЫХ
Редакция {CONSENT_VERSION}. Оформляется отдельно от других документов.

{intro}

Свободно и осознанно разрешаю SportStat обрабатывать мои имя, адрес электронной почты, роль, данные регистрации и сведения о спортивных активностях с целью создания и ведения личного кабинета, работы дневника и предоставления статистики.
Операции: сбор, запись, хранение, систематизация, уточнение, использование, обезличивание при необходимости, блокирование и удаление с применением автоматизированных средств.
Согласие действует до отзыва или прекращения обработки по законным основаниям. Отозвать его можно через обращение к оператору или удаление аккаунта, при этом обработка может продолжаться, если законом предусмотрено иное основание.
Распространение данных неопределённому кругу лиц не разрешаю. Маркетинговое согласие не предоставляю.

ВАЖНО: перед реальным запуском заполнить сведения об операторе и проверить документ у юриста."""
    health = f"""ОТДЕЛЬНОЕ РАЗРЕШЕНИЕ НА ВВОД И ОБРАБОТКУ ФИЗИОЛОГИЧЕСКИХ ПОКАЗАТЕЛЕЙ
Редакция {CONSENT_VERSION}

{intro}

Дополнительно разрешаю сохранять и анализировать введённые мной показатели: вес, рост, пульс покоя, пульс во время тренировки. Доступ к ним по умолчанию есть только у меня.
Показатели могут относиться к специальным категориям персональных данных о состоянии здоровья. Для реального использования необходимо установить законное основание и, если требуется письменное согласие, получить его с юридически действительной подписью. Обычная отметка checkbox сама по себе НЕ является такой подписью.
При отсутствии этого отдельного разрешения функциональность измерений и записи пульса заблокирована.

Этот документ предназначен для учебного прототипа."""
    return {'version': CONSENT_VERSION, 'policy_version': POLICY_VERSION, 'operator':op,
            'policy':policy,'personal_data':basic,'health_data':health,
            'personal_hash':hashlib.sha256(basic.encode('utf-8')).hexdigest(),
            'health_hash':hashlib.sha256(health.encode('utf-8')).hexdigest()}


def has_consent(db: Session, user_id, consent_type: str):
    from .models import UserConsent
    record = db.scalar(select(UserConsent).where(UserConsent.user_id==user_id,UserConsent.consent_type==consent_type).order_by(UserConsent.id.desc()).limit(1))
    if record is None:
        return False
    doc=documents()
    expected_hash=doc['personal_hash'] if consent_type=='personal_data' else doc['health_hash']
    return record.document_version==doc['version'] and record.document_hash==expected_hash


def save_consent(db: Session, user, consent_type: str):
    from .models import UserConsent
    if consent_type not in ('personal_data','health_data'):
        raise HTTPException(status_code=422,detail='Неизвестный тип согласия')
    if consent_type=='health_data' and user.role!='athlete':
        raise HTTPException(status_code=403,detail='Разрешение на физиологические показатели доступно только спортсмену')
    if not has_consent(db, user.id, consent_type):
        doc=documents()
        hash_value=doc['personal_hash'] if consent_type=='personal_data' else doc['health_hash']
        db.add(UserConsent(user_id=user.id,consent_type=consent_type,document_version=doc['version'],document_hash=hash_value))


def ensure_health(db: Session, user):
    if not has_consent(db,user.id,'health_data'):
        raise HTTPException(status_code=403,detail='Для сохранения физиологических показателей необходимо отдельное согласие в настройках приватности')
