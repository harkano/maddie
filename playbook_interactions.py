# import boto3 # This is unused in this file.
import json
from storage import info_from_s3, get_s3_client, upload_to_s3, get_files_from_dir, s3_delete, get_char_files_from_dir
from language_handler import get_translation
from utils import get_moves as get_moves_json_array, get_key_and_content_from_message, get_args_from_content, format_labels, validate_labels, get_folder_from_message, get_key_from_ctx, get_key_and_content_from_ctx, format_labels_changed, get_channel_from_ctx
from constants import  LABELS, VALUE, LOCKED, POTENTIAL, PENDING_ADVANCEMENTS, CONDITIONS, MOVES, ADVANCEMENT, MAX_LABEL_VALUE, MIN_LABEL_VALUE, PLAYBOOK_INTERACTIONS, DESCRIPTION, TAKEN, ID, PICKED, PLAYBOOK, SHORT_NAME, SPECIAL, ADULT

# These are the auxiliar functions

def label_is_not_editable(label, border_value):
    locked = label[LOCKED]
    value = label[VALUE]

    return locked or value == border_value


def get_label_has_border_value_text(label_name, label, direction, lang):
    value = label[VALUE]
    locked = label[LOCKED]

    if locked:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.is_locked')(get_translation(lang, f'labels.{label_name}'))

    return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.value_is_in_border')(value, get_translation(lang, f'labels.{label_name}'), direction)


def format_conditions(conditions, lang):
    if not len(conditions):
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.condition_not_marked')

    response = get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.youre')

    for condition in conditions:
        if conditions[condition]:
            response = response + f"  - {get_translation(lang, f'conditions.{condition}')}\n"

    return response

def format_conditions_slash(conditions, lang, condition, what):
    if not len(conditions):
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.condition_not_marked')
    if what == 'mark':
        response = get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.marked')
    elif what == 'clear':
        response = get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.cleared')
    response = response + f"{get_translation(lang, f'conditions.{condition}')}\n"
    response = response + get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.youre')

    for condition in conditions:
        if conditions[condition]:
            response = response + f"  - {get_translation(lang, f'conditions.{condition}')}\n"

    return response


def get_condition_is_unchangable(is_marked, lang):
    dont = ''
    if not is_marked:
        dont = get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.dont')
    
    return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.condition_status')(dont)

def invert_condition(message, compare_to, lang):
    key, content = get_key_and_content_from_message(message)
    condition_name_og = get_args_from_content(content)
    condition_name = get_translation(lang, f'inverted_conditions.{condition_name_og}')

    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')

    conditions = char_info[CONDITIONS]

    if condition_name not in conditions:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.invalid_condition')

    condition_to_mark = conditions[condition_name]

    if condition_to_mark == compare_to:
        return get_condition_is_unchangable(compare_to, lang)

    char_info[CONDITIONS][condition_name] = compare_to

    upload_to_s3(char_info, key, s3_client)

    return format_conditions(char_info[CONDITIONS], lang)

def invert_condition_slash(ctx, lang, condition, what):
    key = get_key_from_ctx(ctx)
    condition_name_og = condition
    condition_name = get_translation(lang, f'inverted_conditions.{condition_name_og}')

    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')

    conditions = char_info[CONDITIONS]

    if condition_name not in conditions:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.invalid_condition')

    condition_to_mark = conditions[condition_name]

    if conditions[condition] == False:
        conditions[condition] = True
    elif conditions[condition] == True:
        conditions[condition] = False

    #if condition_to_mark == compare_to:
        #return get_condition_is_unchangable(compare_to, lang)

    #char_info[CONDITIONS][condition_name] = compare_to

    upload_to_s3(char_info, key, s3_client)

    char_name = char_info.get('characterName', 'Unknown')
    player_name = char_info.get('playerName', 'Unknown')
    result = format_conditions_slash(char_info[CONDITIONS], lang, condition, what)
    return f"**{char_name}** ({player_name}):\n{result}"



def format_moves(moves):
    return ''


def format_advance_list(advance_list, list_name, lang):
    response = get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.{list_name}') + '\n'

    for advance_key in advance_list:
        advance = advance_list[advance_key]
        description = advance[DESCRIPTION]
        response = response + '• '
        if advance[TAKEN]:
            response = response + get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.taken')

        response = response + get_translation(lang, f'playbooks.advances.{description}') + '\n'

    return response

def format_advancements(advancements, lang):
    basic = advancements['basic']
    advanced = advancements['advanced']

    formated_basic = format_advance_list(basic, 'basic', lang)
    formated_advanced = format_advance_list(advanced, 'advanced', lang)

    return formated_basic + formated_advanced

# These are the functions that edit the data in the characters s3 file

def edit_labels(message, lang):
    key, content = get_key_and_content_from_message(message)
    label_to_increase_name_og, label_to_decrease_name_og = get_args_from_content(content)

    if label_to_increase_name_og == label_to_decrease_name_og:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.different_labels')

    label_to_increase_name = get_translation(lang, f'inverted_labels.{label_to_increase_name_og}')
    label_to_decrease_name = get_translation(lang, f'inverted_labels.{label_to_decrease_name_og}')

    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')

    labels = char_info[LABELS]

    labels_do_not_exist = validate_labels(lang, [label_to_increase_name_og, label_to_decrease_name_og])
    if labels_do_not_exist:
        return labels_do_not_exist

    label_to_increase = labels[label_to_increase_name]
    label_to_increase_value = label_to_increase[VALUE]
    label_to_decrease = labels[label_to_decrease_name]
    label_to_decrease_value = label_to_decrease[VALUE]

    if label_is_not_editable(label_to_increase, MAX_LABEL_VALUE):
        up = get_translation(lang,  f'{PLAYBOOK_INTERACTIONS}.up')
        return get_label_has_border_value_text(label_to_increase_name, label_to_increase, up, lang)

    if label_is_not_editable(label_to_decrease, MIN_LABEL_VALUE):
        down = get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.down')
        return get_label_has_border_value_text(label_to_decrease_name, label_to_decrease, down, lang)

    labels[label_to_increase_name][VALUE] = label_to_increase_value + 1
    labels[label_to_decrease_name][VALUE] = label_to_decrease_value - 1

    upload_to_s3(char_info, key, s3_client)

    return format_labels(labels, lang)

def edit_labels_slash(ctx, lang, labelup, labeldown):
    key = get_key_from_ctx(ctx)
    label_to_increase_name_og = labelup
    label_to_decrease_name_og = labeldown

    if label_to_increase_name_og == label_to_decrease_name_og:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.different_labels')

    label_to_increase_name = get_translation(lang, f'inverted_labels.{label_to_increase_name_og}')
    label_to_decrease_name = get_translation(lang, f'inverted_labels.{label_to_decrease_name_og}')

    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')

    labels = char_info[LABELS]

    labels_do_not_exist = validate_labels(lang, [label_to_increase_name_og, label_to_decrease_name_og])
    if labels_do_not_exist:
        return labels_do_not_exist

    label_to_increase = labels[label_to_increase_name]
    label_to_increase_value = label_to_increase[VALUE]
    label_to_decrease = labels[label_to_decrease_name]
    label_to_decrease_value = label_to_decrease[VALUE]

    if label_is_not_editable(label_to_increase, MAX_LABEL_VALUE):
        up = get_translation(lang,  f'{PLAYBOOK_INTERACTIONS}.up')
        return get_label_has_border_value_text(label_to_increase_name, label_to_increase, up, lang)

    if label_is_not_editable(label_to_decrease, MIN_LABEL_VALUE):
        down = get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.down')
        return get_label_has_border_value_text(label_to_decrease_name, label_to_decrease, down, lang)

    labels[label_to_increase_name][VALUE] = label_to_increase_value + 1
    labels[label_to_decrease_name][VALUE] = label_to_decrease_value - 1

    upload_to_s3(char_info, key, s3_client)

    return format_labels_changed(labels, lang, label_to_increase_name, label_to_decrease_name)

def lock_label(message, lang):
    key, content = get_key_and_content_from_message(message)
    label_to_lock_name_og = get_args_from_content(content)
    label_to_lock_name = get_translation(lang, f'inverted_labels.{label_to_lock_name_og}')

    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')

    labels = char_info[LABELS]

    label_does_not_exist = validate_labels(lang, [label_to_lock_name_og])
    if label_does_not_exist:
        return label_does_not_exist

    label_to_lock = labels[label_to_lock_name]

    if label_to_lock[LOCKED]:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.already_locked')(get_translation(lang, f'labels.{label_to_lock_name}'))

    labels[label_to_lock_name][LOCKED] = True

    upload_to_s3(char_info, key, s3_client)

    return format_labels(labels, lang)

def lock_label_slash(ctx, lang, label_to_lock_name_og):
    key = get_key_from_ctx(ctx)
    label_to_lock_name = get_translation(lang, f'inverted_labels.{label_to_lock_name_og}')

    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')

    labels = char_info[LABELS]

    label_does_not_exist = validate_labels(lang, [label_to_lock_name_og])
    if label_does_not_exist:
        return label_does_not_exist

    label_to_lock = labels[label_to_lock_name]

    if label_to_lock[LOCKED]:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.already_locked')(get_translation(lang, f'labels.{label_to_lock_name}'))

    labels[label_to_lock_name][LOCKED] = True

    upload_to_s3(char_info, key, s3_client)

    return format_labels(labels, lang)


def mark_potential(message, lang):
    key, _content = get_key_and_content_from_message(message)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')

    potential = char_info[POTENTIAL]

    if potential == 4:
        char_info[POTENTIAL] = 0
        char_info[PENDING_ADVANCEMENTS] = char_info[PENDING_ADVANCEMENTS] + 1
        potential = 0
        upload_to_s3(char_info, key, s3_client)
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.congrats_pending_advancements')(char_info[PENDING_ADVANCEMENTS])

    potential = potential + 1
    char_info[POTENTIAL] = potential

    upload_to_s3(char_info, key, s3_client)
    return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.congrats_potential')(potential)

def mark_potential_slash(ctx, lang):
    key = get_key_from_ctx(ctx)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')

    potential = char_info[POTENTIAL]

    if potential == 4:
        char_info[POTENTIAL] = 0
        char_info[PENDING_ADVANCEMENTS] = char_info[PENDING_ADVANCEMENTS] + 1
        potential = 0
        upload_to_s3(char_info, key, s3_client)
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.congrats_pending_advancements')(char_info[PENDING_ADVANCEMENTS])

    potential = potential + 1
    char_info[POTENTIAL] = potential

    upload_to_s3(char_info, key, s3_client)
    return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.congrats_potential')(potential)


def remove_potential(message, lang):
    key, _content = get_key_and_content_from_message(message)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')

    potential = char_info[POTENTIAL]
    if potential > 0:
        potential = potential - 1
        char_info[POTENTIAL] = potential
        upload_to_s3(char_info, key, s3_client)
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.congrats_potential')(potential)
    elif potential == 0:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.nopotential')


def remove_potential_slash(ctx, lang):
    key = get_key_from_ctx(ctx)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')

    potential = char_info[POTENTIAL]
    if potential > 0:
        potential = potential - 1
        char_info[POTENTIAL] = potential
        upload_to_s3(char_info, key, s3_client)
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.congrats_potential')(potential)
    elif potential == 0:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.nopotential')



def mark_condition(message, lang):
    return invert_condition(message, True, lang)


def condition_slash(ctx, lang, condition, what):
    return invert_condition_slash(ctx, lang, condition, what)


def clear_condition(message, lang):
    return invert_condition(message, False, lang)

# def clear_condition_slash(ctx, lang,condition):
#     return invert_condition_slash(ctx, False, lang, condition)


def replicate_character(ctx, lang, channel_id):
    key, content = get_key_and_content_from_ctx(ctx)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.existing_character')
    link_server = channel_id
    file_list = get_files_from_dir('playbooks', s3_client)
    template_key = f'playbooks/blank'
    matching_files = list(filter(lambda file_info: file_info["Key"] == f'{template_key}', file_list["Contents"]))
    template = info_from_s3(template_key, s3_client)
    upload_to_s3(template, key, s3_client)
    return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.character_replication')(character_name, formated_playbook_name)

def create_character(message, lang):
    key, content = get_key_and_content_from_message(message)
    s3_client = get_s3_client()

    char_info = info_from_s3(key, s3_client)
    if char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.existing_character')

    playbook_name, character_name, player_name, label_to_increase_og = get_args_from_content(content)

    label_does_not_exist = validate_labels(lang, [label_to_increase_og])
    if label_does_not_exist:
        return label_does_not_exist

    label_to_increase = get_translation(lang, f'inverted_labels.{label_to_increase_og}')
    translated_name = get_translation(lang, f'playbooks.names.{playbook_name}')
    file_list = get_files_from_dir('playbooks', s3_client)
    template_key = f'playbooks/{translated_name}'

    matching_files = list(filter(lambda file_info: file_info["Key"] == f'{template_key}', file_list["Contents"]))

    if not matching_files:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_template')(playbook_name)

    template = info_from_s3(template_key, s3_client)

    template[LABELS][label_to_increase][VALUE] = template[LABELS][label_to_increase][VALUE] + 1
    template['characterName'] = character_name
    template['playerName'] = player_name

    upload_to_s3(template, key, s3_client)

    formated_playbook_name = playbook_name.capitalize()
    return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.congrats_on_creation')(character_name, formated_playbook_name)

def create_character_slash(ctx, lang, playbook_name, character_name, player_name, label_to_increase_og):
    key = get_key_from_ctx(ctx)
    s3_client = get_s3_client()

    char_info = info_from_s3(key, s3_client)
    if char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.existing_character')

    label_does_not_exist = validate_labels(lang, [label_to_increase_og])
    if label_does_not_exist:
        return label_does_not_exist

    label_to_increase = get_translation(lang, f'inverted_labels.{label_to_increase_og}')
    translated_name = get_translation(lang, f'playbooks.names.{playbook_name}')
    file_list = get_files_from_dir('playbooks', s3_client)
    template_key = f'playbooks/{translated_name}'

    matching_files = list(filter(lambda file_info: file_info["Key"] == f'{template_key}', file_list["Contents"]))

    if not matching_files:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_template')(playbook_name)

    template = info_from_s3(template_key, s3_client)

    template[LABELS][label_to_increase][VALUE] = template[LABELS][label_to_increase][VALUE] + 1
    template['characterName'] = character_name
    template['playerName'] = player_name

    upload_to_s3(template, key, s3_client)

    formated_playbook_name = playbook_name.capitalize()
    return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.congrats_on_creation')(character_name, formated_playbook_name)

def delete_character(message, lang):
    key, content = get_key_and_content_from_message(message)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if char_info:
        character_name = char_info['characterName']
        formated_playbook_name = char_info['playbook'].capitalize()
        s3_delete(key, s3_client)
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.character_deletion')(character_name, formated_playbook_name)
    if not char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')

def delete_character_ctx(ctx, lang):
    key = get_key_from_ctx(ctx)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if char_info:
        character_name = char_info['characterName']
        formated_playbook_name = char_info['playbook'].capitalize()
        s3_delete(key, s3_client)
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.character_deletion')(character_name, formated_playbook_name)
    if not char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')


# These are the functions that get the data in the characters s3 file

def get_character(message):
    key, _content = get_key_and_content_from_message(message)
    s3_client = get_s3_client()
    return info_from_s3(key, s3_client)

def get_character_ctx(ctx):
    key = get_key_and_content_from_ctx(ctx)
    s3_client = get_s3_client()
    return info_from_s3(key, s3_client)


#def get_all_characters(message):
#    key, _content = get_folder_from_message(message)
#    s3_client = get_s3_client()
#    return info_from_s3(key, s3_client)

def get_labels(message, lang):
    key, _content = get_key_and_content_from_message(message)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')

    return format_labels(char_info[LABELS], lang)


def get_labels_slash(ctx, lang):
    key = get_key_from_ctx(ctx)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return None, get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')
    return char_info


def get_conditions(message, lang):
    key, _content = get_key_and_content_from_message(message)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')
    return format_conditions(char_info[CONDITIONS], lang)


def build_character_sheet_embed(char_info, lang='en'):
    import discord
    char_name = char_info.get('characterName', 'Unknown')
    playbook = char_info.get('playbook', 'Unknown').capitalize()
    player_name = char_info.get('playerName', 'Unknown')
    replica_note = " (Replica)" if char_info.get('replicate_key') else ""

    embed = discord.Embed(
        title=f"{char_name}{replica_note}",
        description=f"A **{playbook}** played by {player_name}",
        color=0x53B0B9
    )

    # Labels
    labels = char_info.get('labels', {})
    label_lines = []
    for label_key in ['danger', 'freak', 'superior', 'savior', 'mundane', 'soldier']:
        if label_key in labels:
            lbl = labels[label_key]
            val = lbl.get('value', 0)
            sign = '+' if isinstance(val, (int, float)) and val >= 0 else ''
            lock = ' 🔒' if lbl.get('locked', False) else ''
            label_lines.append(f"**{label_key.capitalize()}:** {sign}{val}{lock}")
    embed.add_field(
        name="Labels",
        value='\n'.join(label_lines) if label_lines else "None",
        inline=True
    )

    # Conditions
    conditions = char_info.get('conditions', {})
    marked = [f"❌ {name.capitalize()}" for name, is_marked in conditions.items() if is_marked]
    embed.add_field(
        name="Conditions",
        value='\n'.join(marked) if marked else "✅ Clear",
        inline=True
    )

    # Potential & Advancements
    potential = char_info.get('potential', 0)
    pending = char_info.get('pendingAdvancements', 0)
    advs = char_info.get(ADVANCEMENT, {})
    taken_count = sum(
        1
        for cat in ('basic', 'advanced')
        for adv_data in advs.get(cat, {}).values()
        if adv_data.get(TAKEN, False)
    )
    embed.add_field(
        name="Progress",
        value=f"**Potential:** {potential}/5\n**Pending Adv.:** {pending}\n**Taken Adv.:** {taken_count}",
        inline=True
    )

    # Picked Moves
    picked_ids = [m.get('id') for m in char_info.get('moves', []) if m.get('picked', False)]
    if picked_ids:
        all_moves = get_moves_json_array(lang).get('moves', [])
        moves_by_id = {m.get('id'): m.get('capital', f"Move {m.get('id')}") for m in all_moves}
        move_lines = [f"• {moves_by_id.get(mid, f'Move {mid}')}" for mid in picked_ids]
        moves_text = '\n'.join(move_lines)
        if len(moves_text) > 1024:
            moves_text = moves_text[:1020] + "..."
        embed.add_field(name="Moves", value=moves_text, inline=False)

    # Influence (only if holding influence over anyone)
    influence_over = char_info.get('influenceOver', [])
    held = [entry['id'] for entry in influence_over if entry.get('hasInfluence')]
    if held:
        embed.add_field(name="Influence Over", value=', '.join(held)[:1024], inline=False)

    return embed


def build_labels_embed(char_info):
    import discord
    char_name = char_info.get('characterName', 'Unknown')
    labels = char_info.get('labels', {})
    lines = []
    label_order = ['danger', 'freak', 'superior', 'savior', 'mundane', 'soldier']
    for label_key in label_order:
        if label_key in labels:
            label = labels[label_key]
            value = label.get('value', 0)
            locked = label.get('locked', False)
            status = ' 🔒' if locked else ''
            lines.append(f"**{label_key.capitalize()}:** {value}{status}")
    description = '\n'.join(lines) if lines else 'No labels found.'
    embed = discord.Embed(
        title=f"{char_name}'s Labels",
        description=description,
        color=0x3498DB
    )
    embed.set_footer(text="Select a label to increase and a label to decrease, then apply the shift.")
    return embed

def build_conditions_embed(char_info):
    import discord
    char_name = char_info.get('characterName', 'Unknown')
    embed = discord.Embed(
        title=f"{char_name}'s Conditions",
        description="Select a condition below to toggle it marked or cleared.",
        color=0xE74C3C
    )
    conditions = char_info.get('conditions', {})
    for cond_name, is_marked in conditions.items():
        status = '\u274C Marked' if is_marked else '\u2705 Clear'
        embed.add_field(name=f"{status} — {cond_name}", value='\u200b', inline=False)
    if not embed.fields:
        embed.description = "No conditions found."
    return embed

def get_conditions_slash(ctx, lang):
    key = get_key_from_ctx(ctx)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return None, get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')
    return char_info


def get_potential(message, lang):
    key, _content = get_key_and_content_from_message(message)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')

    potential = char_info[POTENTIAL]

    return get_translation(lang,  f'{PLAYBOOK_INTERACTIONS}.potential')(potential)


def get_moves(message, lang):
    key, _content = get_key_and_content_from_message(message)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')

    return format_moves(char_info[MOVES])

def build_moves_embed(char_info, all_moves):
    import discord
    char_name = char_info.get('characterName', 'Unknown')
    playbook = char_info.get('playbook', '').capitalize()
    embed = discord.Embed(
        title=f"{char_name}'s Moves",
        description=f"{playbook} — select a move below to toggle it on or off.",
        color=0x53B0B9
    )
    character_moves = char_info.get('moves', [])
    for char_move in character_moves:
        move_id = char_move.get('id')
        picked = char_move.get('picked', False)
        move_data = next((m for m in all_moves if m['id'] == move_id), None)
        if move_data:
            move_name = move_data.get('capital', f'Move {move_id}')
            move_text = move_data.get('blob', 'No description available.')
            status = '✅ Taken' if picked else '⬜ Not Taken'
            embed.add_field(
                name=f"{status} — {move_name}",
                value=move_text[:1024],
                inline=False
            )
    if not embed.fields:
        embed.description = "No moves found on your character sheet."
    return embed

def get_moves_slash(ctx, lang):
    key = get_key_from_ctx(ctx)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return None, get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')

    with open('data.json', 'r') as f:
        all_moves = json.load(f)['moves']

    return char_info, all_moves


def toggle_move_picked(ctx, move_id, picked):
    key = get_key_from_ctx(ctx)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return "I'm sorry but it appears you have no character created"

    character_moves = char_info.get('moves', [])
    move = next((m for m in character_moves if str(m.get('id')) == str(move_id)), None)
    if not move:
        return f"Move not found on your character sheet."

    move['picked'] = picked
    upload_to_s3(char_info, key, s3_client)

    with open('data.json', 'r') as f:
        all_moves = json.load(f)['moves']
    move_data = next((m for m in all_moves if str(m['id']) == str(move_id)), None)
    move_name = move_data.get('capital', f'Move {move_id}') if move_data else f'Move {move_id}'

    char_name = char_info.get('characterName', 'Unknown')
    player_name = char_info.get('playerName', 'Unknown')
    status = "selected" if picked else "removed"
    return f"**{char_name}** ({player_name}) has {status} **{move_name}**."


def get_pending_advancements(message, lang):
    key, _content = get_key_and_content_from_message(message)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')
    pending_advancements = char_info[PENDING_ADVANCEMENTS]

    return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.pending_advancements')(pending_advancements)


def get_advancements(message, lang):
    key, _content = get_key_and_content_from_message(message)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')

    return format_advancements(char_info[ADVANCEMENT], lang)

def build_advancements_embed(char_info):
    import discord
    from language_handler import get_translation
    char_name = char_info.get('characterName', 'Unknown')
    lang = 'en'
    advancements = char_info.get(ADVANCEMENT, {})
    pending = char_info.get(PENDING_ADVANCEMENTS, 0)

    lines = []
    lines.append(f"**Pending Advancements:** {pending}")
    lines.append("")

    basic = advancements.get('basic', {})
    advanced = advancements.get('advanced', {})

    if basic:
        lines.append("**Basic:**")
        for adv_key, adv_data in basic.items():
            taken = adv_data.get(TAKEN, False)
            description = adv_data.get(DESCRIPTION, '')
            adv_text = (get_translation(lang, f'playbooks.advances.{description}') if description else None) or adv_key
            status = '✅' if taken else '⬜'
            lines.append(f"{status} {adv_text}")

    if advanced:
        lines.append("")
        lines.append("**Advanced:**")
        for adv_key, adv_data in advanced.items():
            taken = adv_data.get(TAKEN, False)
            description = adv_data.get(DESCRIPTION, '')
            adv_text = (get_translation(lang, f'playbooks.advances.{description}') if description else None) or adv_key
            status = '✅' if taken else '⬜'
            lines.append(f"{status} {adv_text}")

    embed = discord.Embed(
        title=f"{char_name}'s Advancements",
        description='\n'.join(lines),
        color=0x9B59B6
    )
    embed.set_footer(text="Select an advancement to toggle it taken or available.")
    return embed

def get_advancements_slash(ctx, lang):
    key = get_key_from_ctx(ctx)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return None, get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')
    return char_info

def toggle_advancement_slash(ctx, lang, advance_key):
    key = get_key_from_ctx(ctx)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return "I'm sorry but it appears you have no character created"

    advancements = char_info.get(ADVANCEMENT, {})
    adv_data = None
    adv_type = None

    if 'basic' in advancements and advance_key in advancements['basic']:
        adv_data = advancements['basic'][advance_key]
        adv_type = 'basic'
    elif 'advanced' in advancements and advance_key in advancements['advanced']:
        adv_data = advancements['advanced'][advance_key]
        adv_type = 'advanced'

    if not adv_data:
        return f"Advancement '{advance_key}' not found."

    new_taken = not adv_data.get(TAKEN, False)
    adv_data[TAKEN] = new_taken
    upload_to_s3(char_info, key, s3_client)

    description = adv_data.get(DESCRIPTION, '')
    adv_text = (get_translation(lang, f'playbooks.advances.{description}') if description else None) or advance_key
    char_name = char_info.get('characterName', 'Unknown')
    player_name = char_info.get('playerName', 'Unknown')
    status = "taken" if new_taken else "marked available"

    return f"**{char_name}** ({player_name}) has {status} **{adv_text}**."

def get_sheet(message, lang):
    key, _content = get_key_and_content_from_message(message)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')
    return char_info

def get_advancement_description(char_info, advance_key):
    """Get the description field for an advancement by key."""
    advancements = char_info.get(ADVANCEMENT, {})
    for category in ['basic', 'advanced']:
        if category in advancements and advance_key in advancements[category]:
            return advancements[category][advance_key].get(DESCRIPTION, '')
    return None

def is_special_advancement(description):
    """Check if an advancement requires special handling."""
    return description in [
        'lock',
        'rearrange',
        'loseInfluence',
        'lockSoldier',
        'plusOne',
        'mentorLabel',
        'maskLabel',
        'moreRoles',
        'flares',
        'resources',
        'moveYouPlaybook',
        'moveOtherPlaybook',
        'adult',
    ]

def apply_lock_advancement(ctx, lang, lock_label_key, add_label_key):
    """Apply the lock advancement: lock one label, add +1 to another."""
    key = get_key_from_ctx(ctx)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return "I'm sorry but it appears you have no character created"

    labels = char_info.get(LABELS, {})

    # Validate labels exist
    if lock_label_key not in labels or add_label_key not in labels:
        return "Invalid label selection."

    # Lock the label
    labels[lock_label_key][LOCKED] = True

    # Add +1 to the other label (capped at MAX_LABEL_VALUE)
    from constants import MAX_LABEL_VALUE
    current_value = labels[add_label_key][VALUE]
    if current_value < MAX_LABEL_VALUE:
        labels[add_label_key][VALUE] = current_value + 1

    upload_to_s3(char_info, key, s3_client)

    char_name = char_info.get('characterName', 'Unknown')
    player_name = char_info.get('playerName', 'Unknown')
    lock_label_name = get_translation(lang, f'labels.{lock_label_key}')
    add_label_name = get_translation(lang, f'labels.{add_label_key}')

    return f"**{char_name}** ({player_name}) locked **{lock_label_name}** and added +1 to **{add_label_name}**."

def apply_rearrange_advancement(ctx, lang, add_label_key):
    """Apply the rearrange advancement: pick which label gets the +1."""
    key = get_key_from_ctx(ctx)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return "I'm sorry but it appears you have no character created"

    labels = char_info.get(LABELS, {})

    if add_label_key not in labels:
        return "Invalid label selection."

    # Add +1 to the chosen label (capped at MAX_LABEL_VALUE)
    from constants import MAX_LABEL_VALUE
    current_value = labels[add_label_key][VALUE]
    if current_value < MAX_LABEL_VALUE:
        labels[add_label_key][VALUE] = current_value + 1

    upload_to_s3(char_info, key, s3_client)

    char_name = char_info.get('characterName', 'Unknown')
    player_name = char_info.get('playerName', 'Unknown')
    add_label_name = get_translation(lang, f'labels.{add_label_key}')

    return f"**{char_name}** ({player_name}) rearranged labels and added +1 to **{add_label_name}**."

def apply_lose_influence_advancement(ctx, lang, target_name, add_label_key):
    """Apply the lose influence advancement: remove influence, add +1 to a label."""
    key = get_key_from_ctx(ctx)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return "I'm sorry but it appears you have no character created"

    # Remove the influence
    influence_over = char_info.get('influenceOver', [])
    target_char = None
    for char in influence_over:
        if char['id'] == target_name:
            char['hasInfluence'] = False
            target_char = char['id']
            break

    if not target_char:
        return f"Could not find influence over {target_name}."

    # Add +1 to the label
    labels = char_info.get(LABELS, {})
    if add_label_key not in labels:
        return "Invalid label selection."

    from constants import MAX_LABEL_VALUE
    current_value = labels[add_label_key][VALUE]
    if current_value < MAX_LABEL_VALUE:
        labels[add_label_key][VALUE] = current_value + 1

    upload_to_s3(char_info, key, s3_client)

    char_name = char_info.get('characterName', 'Unknown')
    player_name = char_info.get('playerName', 'Unknown')
    add_label_name = get_translation(lang, f'labels.{add_label_key}')

    return f"**{char_name}** ({player_name}) removed influence from **{target_name}** and added +1 to **{add_label_name}**."

def apply_plus_one_two_labels_advancement(ctx, lang, label1_key, label2_key):
    """Apply the 'Add +1 to any two Labels' advancement (e.g. Delinquent)."""
    key = get_key_from_ctx(ctx)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return "I'm sorry but it appears you have no character created"

    if label1_key == label2_key:
        return "You must select two different labels."

    labels = char_info.get(LABELS, {})
    if label1_key not in labels or label2_key not in labels:
        return "Invalid label selection."

    from constants import MAX_LABEL_VALUE
    for lbl_key in (label1_key, label2_key):
        if labels[lbl_key][VALUE] >= MAX_LABEL_VALUE:
            lbl_name = get_translation(lang, f'labels.{lbl_key}').capitalize()
            return f"**{lbl_name}** is already at the maximum value (+{MAX_LABEL_VALUE})."

    labels[label1_key][VALUE] += 1
    labels[label2_key][VALUE] += 1

    upload_to_s3(char_info, key, s3_client)

    char_name = char_info.get('characterName', 'Unknown')
    player_name = char_info.get('playerName', 'Unknown')
    lbl1_name = get_translation(lang, f'labels.{label1_key}').capitalize()
    lbl2_name = get_translation(lang, f'labels.{label2_key}').capitalize()

    return f"**{char_name}** ({player_name}) added +1 to **{lbl1_name}** and **{lbl2_name}**."

def apply_lock_soldier_advancement(ctx, lang, add_label_key):
    """Apply the Soldier advancement: lock Soldier and add +1 to a chosen label."""
    key = get_key_from_ctx(ctx)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return "I'm sorry but it appears you have no character created"

    labels = char_info.get(LABELS, {})
    if add_label_key not in labels:
        return "Invalid label selection."

    if 'soldier' in labels:
        labels['soldier'][LOCKED] = True

    from constants import MAX_LABEL_VALUE
    current_value = labels[add_label_key][VALUE]
    if current_value < MAX_LABEL_VALUE:
        labels[add_label_key][VALUE] = current_value + 1

    upload_to_s3(char_info, key, s3_client)

    char_name = char_info.get('characterName', 'Unknown')
    player_name = char_info.get('playerName', 'Unknown')
    add_label_name = get_translation(lang, f'labels.{add_label_key}').capitalize()
    return f"**{char_name}** ({player_name}) locked **Soldier** and added +1 to **{add_label_name}**."


def apply_mentor_label_advancement(ctx, lang, label_key):
    """Apply the Protégé advancement: add +2 to the Label your mentor embodies or denies."""
    key = get_key_from_ctx(ctx)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return "I'm sorry but it appears you have no character created"

    labels = char_info.get(LABELS, {})
    if label_key not in labels:
        return "Invalid label selection."

    from constants import MAX_LABEL_VALUE
    current_value = labels[label_key][VALUE]
    if current_value > MAX_LABEL_VALUE - 2:
        lbl_name = get_translation(lang, f'labels.{label_key}').capitalize()
        return f"**{lbl_name}** (currently {current_value}) must be +1 or less to receive +2."

    labels[label_key][VALUE] = current_value + 2
    upload_to_s3(char_info, key, s3_client)

    char_name = char_info.get('characterName', 'Unknown')
    player_name = char_info.get('playerName', 'Unknown')
    lbl_name = get_translation(lang, f'labels.{label_key}').capitalize()
    return f"**{char_name}** ({player_name}) added +2 to **{lbl_name}** (mentor label)."


def apply_mask_label_advancement(ctx, lang, label_key):
    """Apply the Janus advancement: change your mask's Label and add +1 to it."""
    key = get_key_from_ctx(ctx)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return "I'm sorry but it appears you have no character created"

    labels = char_info.get(LABELS, {})
    if label_key not in labels:
        return "Invalid label selection."

    from constants import MAX_LABEL_VALUE
    current_value = labels[label_key][VALUE]
    if current_value < MAX_LABEL_VALUE:
        labels[label_key][VALUE] = current_value + 1
    char_info['maskLabel'] = label_key

    upload_to_s3(char_info, key, s3_client)

    char_name = char_info.get('characterName', 'Unknown')
    player_name = char_info.get('playerName', 'Unknown')
    lbl_name = get_translation(lang, f'labels.{label_key}').capitalize()
    return f"**{char_name}** ({player_name}) changed their mask's Label to **{lbl_name}** and added +1 to it."


def apply_more_roles_advancement(ctx, lang, selected_roles):
    """Apply the Bull advancement: unlock additional Bull's Heart roles."""
    key = get_key_from_ctx(ctx)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return "I'm sorry but it appears you have no character created"

    roles_dict = char_info.setdefault('heart', {}).setdefault('roles', {})
    titles = get_translation(lang, 'playbooks.bull.roles.titles') or {}
    added_names = []
    for r in selected_roles:
        roles_dict[r] = True
        added_names.append(titles.get(r, r.capitalize()))

    upload_to_s3(char_info, key, s3_client)

    char_name = char_info.get('characterName', 'Unknown')
    player_name = char_info.get('playerName', 'Unknown')
    return f"**{char_name}** ({player_name}) unlocked Bull's Heart roles: **{', '.join(added_names)}**."


def apply_flares_advancement(ctx, lang, selected_flares):
    """Apply the Nova advancement: unlock new flares."""
    key = get_key_from_ctx(ctx)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return "I'm sorry but it appears you have no character created"

    flares_dict = char_info.setdefault('flares', {})
    names = get_translation(lang, 'playbooks.nova.names') or {}
    added_names = []
    for f in selected_flares:
        flares_dict[f] = True
        added_names.append(names.get(f, f.capitalize()))

    upload_to_s3(char_info, key, s3_client)

    char_name = char_info.get('characterName', 'Unknown')
    player_name = char_info.get('playerName', 'Unknown')
    return f"**{char_name}** ({player_name}) unlocked Nova flares: **{', '.join(added_names)}**."


def apply_resources_advancement(ctx, lang, selected_resources):
    """Apply the Protégé advancement: add mentor resources."""
    key = get_key_from_ctx(ctx)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return "I'm sorry but it appears you have no character created"

    resources_dict = char_info.setdefault('mentor', {}).setdefault('resources', {})
    names = get_translation(lang, 'playbooks.protege.resources') or {}
    added_names = []
    for res in selected_resources:
        resources_dict[res] = True
        added_names.append(names.get(res, res.capitalize()))

    upload_to_s3(char_info, key, s3_client)

    char_name = char_info.get('characterName', 'Unknown')
    player_name = char_info.get('playerName', 'Unknown')
    return f"**{char_name}** ({player_name}) added mentor resources: **{', '.join(added_names)}**."

def apply_add_own_playbook_move(ctx, lang, move_id):
    """Apply the 'take another move from your playbook' advancement."""
    key = get_key_from_ctx(ctx)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')

    char_moves = char_info.get(MOVES, [])
    move_entry = next((m for m in char_moves if m.get(ID) == move_id), None)
    if not move_entry:
        return "That move is not available for your playbook."

    if move_entry.get(PICKED, False):
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.move_already_taken')

    char_info[PENDING_ADVANCEMENTS] = char_info.get(PENDING_ADVANCEMENTS, 0) - 1
    move_entry[PICKED] = True
    upload_to_s3(char_info, key, s3_client)

    moves_array = get_moves_json_array(lang)[MOVES]
    move_data = next((m for m in moves_array if m.get(ID) == move_id), None)
    move_name = move_data.get(SHORT_NAME, 'Unknown') if move_data else 'Unknown'

    return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.successfully_added_move')(move_name)


def apply_add_other_playbook_move(ctx, lang, move_id):
    """Apply the 'take a move from another playbook' advancement."""
    key = get_key_from_ctx(ctx)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')

    moves_array = get_moves_json_array(lang)[MOVES]
    move_data = next((m for m in moves_array if m.get(ID) == move_id), None)
    if not move_data:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_moves_pb')

    if move_data.get(PLAYBOOK) == char_info.get(PLAYBOOK):
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.your_playbook')

    char_moves = char_info.get(MOVES, [])
    if any(m.get(ID) == move_id for m in char_moves):
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.move_already_taken')

    char_info[PENDING_ADVANCEMENTS] = char_info.get(PENDING_ADVANCEMENTS, 0) - 1
    char_info[MOVES].append({ID: move_id, PICKED: True})
    upload_to_s3(char_info, key, s3_client)

    move_name = move_data.get(SHORT_NAME, 'Unknown')
    return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.successfully_added_move')(move_name)


def apply_add_adult_move(ctx, lang, move_id):
    """Apply the 'take an adult move' advancement."""
    key = get_key_from_ctx(ctx)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')

    moves_array = get_moves_json_array(lang)[MOVES]
    move_data = next((m for m in moves_array if m.get(ID) == move_id), None)
    if not move_data:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_moves_pb')

    if move_data.get(PLAYBOOK) != ADULT:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.not_adult')(move_data.get(SHORT_NAME, 'Unknown'))

    char_moves = char_info.get(MOVES, [])
    if any(m.get(ID) == move_id for m in char_moves):
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.move_already_taken')

    char_info[PENDING_ADVANCEMENTS] = char_info.get(PENDING_ADVANCEMENTS, 0) - 1
    char_info[MOVES].append({ID: move_id, PICKED: True})
    upload_to_s3(char_info, key, s3_client)

    move_name = move_data.get(SHORT_NAME, 'Unknown')
    return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.successfully_added_move')(move_name)


def print_playbook(message, lang):
    key, _content = get_key_and_content_from_message(message)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')
    char_text = f'You are {char_info["characterName"]}, a {char_info["playbook"].capitalize()}.'
    #this case handles if the character is a replica
    if char_info.get('replicate_key'):
#        repl_id = char_info.get('replicate_key').split('/')[1]
#        this_id = message.channel.get("id")
        char_text = f'You are a copy of {char_info["characterName"]}, a {char_info["playbook"].capitalize()}.'
    return char_text

def print_playbook_slash(ctx, lang):
    key = get_key_from_ctx(ctx)
    s3_client = get_s3_client()
    char_info = info_from_s3(key, s3_client)
    if not char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')
    char_text = f'You are {char_info["characterName"]}, a {char_info["playbook"].capitalize()}.'
    #this case handles if the character is a replica
    if char_info.get('replicate_key'):
#        repl_id = char_info.get('replicate_key').split('/')[1]
#        this_id = message.channel.get("id")
        char_text = f'You are a copy of {char_info["characterName"]}, a {char_info["playbook"].capitalize()}.'
    return char_text

def print_party(ctx,lang):
    import os
    key = get_channel_from_ctx(ctx)
    s3_client = get_s3_client()
    party = get_char_files_from_dir(key,s3_client)
    response = "The Party is made up of:\n"
    for player in party:
        if 'settings' not in player: #here we need to ignore settings.json files :D
            player_key = player.split('.')[0]
            char_info = info_from_s3(player_key, s3_client)
            if char_info:
                response = response + f' - {char_info["characterName"]} the {char_info["playbook"].capitalize()} played by {char_info["playerName"]}\n'

    return response

def get_influence(ctx, lang):
    import os
    s3_client = get_s3_client()
    channel_key = get_channel_from_ctx(ctx)
    party = get_char_files_from_dir(channel_key, s3_client)

    char_key = get_key_from_ctx(ctx)
    char_info = info_from_s3(char_key, s3_client)
    if not char_info:
        return get_translation(lang, f'{PLAYBOOK_INTERACTIONS}.no_character')

    #What if they've never checked influence before - add an empty array
    if 'influenceOver' not in char_info:
        char_info['influenceOver'] = []
        #upload_to_s3(char_info, char_key, s3_client)
        party_list = [file for file in list(party) if os.path.basename(file) != "settings.json" and os.path.basename(file) != "settings"]
        if len(party_list) <= 1:
            return 'No other players in the party.'
        for player in party_list:
            if 'settings' not in player:  # here we need to ignore settings.json files :D
                player_key = player.split('.')[0]
                party_info = info_from_s3(player_key, s3_client)
                if party_info:
                    if party_info['characterName'] != char_info['characterName']:
                        char_info['influenceOver'].append({'id': party_info['characterName'], 'hasInfluence': False})
        upload_to_s3(char_info, char_key, s3_client)
    #However if they do have influence make sure the whole party is in the array!
    elif 'influenceOver' in char_info:
        party_list = [file for file in list(party) if os.path.basename(file) != "settings.json" and os.path.basename(file) != "settings"]
        if len(party_list) <= 1:
            return 'No other players in the party.'
        existing_character_names = [influence['id'] for influence in char_info['influenceOver']]
        for player in party_list:
            if 'settings' not in player:  # here we need to ignore settings.json files :D
                player_key = player.split('.')[0]
                party_info = info_from_s3(player_key, s3_client)
                if party_info:
                    if party_info['characterName'] != char_info['characterName'] and party_info['characterName'] not in existing_character_names:
                        char_info['influenceOver'].append({'id': party_info['characterName'], 'hasInfluence': False})
        upload_to_s3(char_info, char_key, s3_client)

    response = char_info
    return response


def invert_influence(ctx, character_name, char_info):
    # Find the character in the influenceOver array and toggle its influence status
    for char in char_info['influenceOver']:
        if char['id'] == character_name:
            char['hasInfluence'] = not char['hasInfluence']
            break

    # Update the character info in S3
    s3_client = get_s3_client()
    char_key = get_key_from_ctx(ctx)
    upload_to_s3(char_info, char_key, s3_client)

generic_playbook_dict = {
  "lock": lock_label,
  "editlabels": edit_labels,
  "potential": mark_potential,
  "removepotential": remove_potential,
  "markcondition": mark_condition,
  "clearcondition": clear_condition,
  "create": create_character,
  "labels": get_labels, 
  "conditions": get_conditions, 
  "get_potential": get_potential, 
  "pending_advancements": get_pending_advancements, 
  "advancements": get_advancements,
  "me": get_sheet,
  "print": print_playbook,
  "deletecharacter": delete_character,
    "replicate": replicate_character,
  "el": edit_labels,
  "cc": clear_condition,
  "mc": mark_condition
}
