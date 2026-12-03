import os
import json
import discord
from discord import app_commands
import logging
from parse import slash_parse
from config_interactions import team_slash
from storage import info_from_s3, get_s3_client, TOP_DIR

logger = logging.getLogger('discord')

async def setup(bot):
    @bot.tree.command(name="editlabels", description="Adjust your labels, one up, one down")
    @app_commands.choices(
        labelup=[
            app_commands.Choice(name="danger", value="danger"),
            app_commands.Choice(name="freak", value="freak"),
            app_commands.Choice(name="superior", value="superior"),
            app_commands.Choice(name="savior", value="savior"),
            app_commands.Choice(name="mundane", value="mundane"),
            app_commands.Choice(name="soldier", value="soldier")
        ],
        labeldown=[
            app_commands.Choice(name="danger", value="danger"),
            app_commands.Choice(name="freak", value="freak"),
            app_commands.Choice(name="superior", value="superior"),
            app_commands.Choice(name="savior", value="savior"),
            app_commands.Choice(name="mundane", value="mundane"),
            app_commands.Choice(name="soldier", value="soldier")
        ]
    )
    async def editlabels(interaction: discord.Interaction, labelup: str, labeldown: str):
        from playbook_interactions import edit_labels_slash
        logger.info(f"{interaction.guild}|{interaction.user.display_name}|{interaction.data}")
        result = edit_labels_slash(interaction, 'en', labelup, labeldown)
        await interaction.response.send_message(result)

    @bot.tree.command(name="condition", description="Mark or clear a condition")
    @app_commands.choices(
        condition=[
            app_commands.Choice(name="afraid", value="afraid"),
            app_commands.Choice(name="angry", value="angry"),
            app_commands.Choice(name="guilty", value="guilty"),
            app_commands.Choice(name="hopeless", value="hopeless"),
            app_commands.Choice(name="insecure", value="insecure"),
            app_commands.Choice(name="damaged", value="damaged")
        ],
        what=[
            app_commands.Choice(name="Mark", value="mark"),
            app_commands.Choice(name="Clear", value="clear")
        ]
    )
    async def condition(interaction: discord.Interaction, condition: str, what: str):
        from playbook_interactions import condition_slash
        logger.info(f"{interaction.guild}|{interaction.user.display_name}|{interaction.data}")
        result = condition_slash(interaction, 'en', condition, what)
        await interaction.response.send_message(result)

    class CreateCharacterModal(discord.ui.Modal, title='Create Character'):
        character_name = discord.ui.TextInput(
            label='Character Name',
            placeholder='What is your character called?',
        )
        player_name = discord.ui.TextInput(
            label='Player Name',
            placeholder="What is the player's name?",
        )

        def __init__(self, playbook_name: str, label_to_increase_og: str):
            super().__init__()
            self.playbook_name = playbook_name
            self.label_to_increase_og = label_to_increase_og

        async def on_submit(self, interaction: discord.Interaction):
            from playbook_interactions import create_character_slash
            logger.info(f"{interaction.guild}|{interaction.user.display_name}|{interaction.data}")
            result = create_character_slash(
                interaction, 'en',
                self.playbook_name,
                self.character_name.value,
                self.player_name.value,
                self.label_to_increase_og
            )
            await interaction.response.send_message(result)

    @bot.tree.command(name="createcharacter", description="Create a character")
    @app_commands.choices(
        playbook_name=[
            app_commands.Choice(name="beacon", value="beacon"),
            app_commands.Choice(name="brain", value="brain"),
            app_commands.Choice(name="bull", value="bull"),
            app_commands.Choice(name="delinquent", value="delinquent"),
            app_commands.Choice(name="doomed", value="doomed"),
            app_commands.Choice(name="harbinger", value="harbinger"),
            app_commands.Choice(name="innocent", value="innocent"),
            app_commands.Choice(name="janus", value="janus"),
            app_commands.Choice(name="joined", value="joined"),
            app_commands.Choice(name="legacy", value="legacy"),
            app_commands.Choice(name="newborn", value="newborn"),
            app_commands.Choice(name="nomad", value="nomad"),
            app_commands.Choice(name="nova", value="nova"),
            app_commands.Choice(name="outsider", value="outsider"),
            app_commands.Choice(name="protege", value="protege"),
            app_commands.Choice(name="reformed", value="reformed"),
            app_commands.Choice(name="scion", value="scion"),
            app_commands.Choice(name="soldier", value="soldier"),
            app_commands.Choice(name="star", value="star"),
            app_commands.Choice(name="transformed", value="transformed"),
            app_commands.Choice(name="ace", value="ace"),
            app_commands.Choice(name="inheritor", value="inheritor"),
            app_commands.Choice(name="persona", value="persona"),
            app_commands.Choice(name="ranger", value="ranger")
        ],
        label_to_increase_og=[
            app_commands.Choice(name="danger", value="danger"),
            app_commands.Choice(name="freak", value="freak"),
            app_commands.Choice(name="superior", value="superior"),
            app_commands.Choice(name="savior", value="savior"),
            app_commands.Choice(name="mundane", value="mundane"),
            app_commands.Choice(name="soldier", value="soldier")
        ]
    )
    async def createcharacter(interaction: discord.Interaction, playbook_name: str, label_to_increase_og: str):
        await interaction.response.send_modal(CreateCharacterModal(playbook_name, label_to_increase_og))

    @bot.tree.command(name="createcharacter5p", description="Create a character using Five Points playbooks")
    @app_commands.choices(
        playbook_name=[
            app_commands.Choice(name="ace", value="ace"),
            app_commands.Choice(name="inheritor", value="inheritor"),
            app_commands.Choice(name="persona", value="persona"),
            app_commands.Choice(name="ranger", value="ranger"),
            app_commands.Choice(name="relic", value="relic"),
            app_commands.Choice(name="ronin", value="ronin"),
            app_commands.Choice(name="royal", value="royal"),
            app_commands.Choice(name="transfer", value="transfer"),
            app_commands.Choice(name="witch", value="witch")
        ],
        label_to_increase_og=[
            app_commands.Choice(name="danger", value="danger"),
            app_commands.Choice(name="freak", value="freak"),
            app_commands.Choice(name="superior", value="superior"),
            app_commands.Choice(name="savior", value="savior"),
            app_commands.Choice(name="mundane", value="mundane")
        ]
    )
    async def createcharacter5p(interaction: discord.Interaction, playbook_name: str, label_to_increase_og: str):
        await interaction.response.send_modal(CreateCharacterModal(playbook_name, label_to_increase_og))

    @bot.tree.command(name="deletecharacter", description="Delete your character from the current channel.")
    async def delete_character(interaction: discord.Interaction):
        from playbook_interactions import delete_character_ctx
        logger.info(f"{interaction.guild}|{interaction.user.display_name}|{interaction.data}")
        result = delete_character_ctx(interaction, 'en')
        await interaction.response.send_message(result)

    @bot.tree.command(name="team", description="Interact with Team Pool")
    @app_commands.choices(
        action=[
            app_commands.Choice(name="Check team pool", value="check"),
            app_commands.Choice(name="Add to team pool", value="increase"),
            app_commands.Choice(name="Spend from team pool", value="decrease"),
            app_commands.Choice(name="Empty team pool", value="empty")
        ]
    )
    async def team(interaction: discord.Interaction, action: str):
        from config_interactions import team_slash
        logger.info(f"{interaction.guild}|{interaction.user.display_name}|{interaction.data}")
        result = team_slash(interaction, 'en', action)
        await interaction.response.send_message(result)

    @bot.tree.command(name="playbooks", description="Playbook team moves, Moment of Truth etc.")
    @app_commands.choices(
        choice=[
            app_commands.Choice(name='Share a triumphant celebration with someone', value='celebrate'),
            app_commands.Choice(name='Share a vulnerability or weakness with someone', value='weakness'),
            app_commands.Choice(name='Moment of Truth!', value='mot')
        ],
        playbook=[
            app_commands.Choice(name="beacon", value="beacon"),
            app_commands.Choice(name="brain", value="brain"),
            app_commands.Choice(name="bull", value="bull"),
            app_commands.Choice(name="delinquent", value="delinquent"),
            app_commands.Choice(name="doomed", value="doomed"),
            app_commands.Choice(name="harbinger", value="harbinger"),
            app_commands.Choice(name="innocent", value="innocent"),
            app_commands.Choice(name="janus", value="janus"),
            app_commands.Choice(name="joined", value="joined"),
            app_commands.Choice(name="legacy", value="legacy"),
            app_commands.Choice(name="newborn", value="newborn"),
            app_commands.Choice(name="nomad", value="nomad"),
            app_commands.Choice(name="nova", value="nova"),
            app_commands.Choice(name="outsider", value="outsider"),
            app_commands.Choice(name="protege", value="protege"),
            app_commands.Choice(name="reformed", value="reformed"),
            app_commands.Choice(name="scion", value="scion"),
            app_commands.Choice(name="soldier", value="soldier"),
            app_commands.Choice(name="star", value="star"),
            app_commands.Choice(name="transformed", value="transformed")
        ]
    )
    async def playbooks(interaction: discord.Interaction, choice: str, playbook: str = None):
        from playbooks import get_playbook_component_slash
        logger.info(f"{interaction.guild}|{interaction.user.display_name}|{interaction.data}")
        result = get_playbook_component_slash(choice, interaction, 'en', playbook)
        await interaction.response.send_message(embed=result)

    @bot.tree.command(name="playbooks5p", description="Playbook team moves, Moment of Truth etc. for Five Points Playbooks")
    @app_commands.choices(
        choice=[
            app_commands.Choice(name='Share a triumphant celebration with someone', value='celebrate'),
            app_commands.Choice(name='Share a vulnerability or weakness with someone', value='weakness'),
            app_commands.Choice(name='Moment of Truth!', value='mot')
        ],
        playbook=[
            app_commands.Choice(name="ace", value="ace"),
            app_commands.Choice(name="inheritor", value="inheritor"),
            app_commands.Choice(name="persona", value="persona"),
            app_commands.Choice(name="ranger", value="ranger"),
            app_commands.Choice(name="relic", value="relic"),
            app_commands.Choice(name="ronin", value="ronin"),
            app_commands.Choice(name="royal", value="royal"),
            app_commands.Choice(name="transfer", value="transfer"),
            app_commands.Choice(name="witch", value="witch")
        ]
    )
    async def playbooks5p(interaction: discord.Interaction, choice: str, playbook: str = None):
        from playbooks import get_playbook_component_slash
        logger.info(f"{interaction.guild}|{interaction.user.display_name}|{interaction.data}")
        result = get_playbook_component_slash(choice, interaction, 'en', playbook)
        await interaction.response.send_message(embed=result)

    class InfluenceView(discord.ui.View):
        def __init__(self, interaction: discord.Interaction, char_info):
            super().__init__(timeout=None)
            self.original_interaction = interaction
            self.char_info = char_info
            self.update_buttons()

        def update_buttons(self):
            self.clear_items()
            for char in self.char_info['influenceOver']:
                style = discord.ButtonStyle.green if char['hasInfluence'] else discord.ButtonStyle.grey
                button = discord.ui.Button(style=style, label=char['id'], custom_id=f"influence_{char['id']}")
                button.callback = self.make_callback(char['id'])
                self.add_item(button)

        def make_callback(self, character_name):
            async def callback(interaction: discord.Interaction):
                if interaction.user.id != self.original_interaction.user.id:
                    await interaction.response.send_message("You are not authorized to change the influence status.", ephemeral=True)
                    return

                from playbook_interactions import invert_influence
                invert_influence(interaction, character_name, self.char_info)
                self.update_buttons()
                await interaction.response.edit_message(content="Toggle influence over characters:", view=self)
            return callback

    class ConditionsView(discord.ui.View):
        def __init__(self, original_interaction, char_info):
            super().__init__()
            self.original_interaction = original_interaction
            self.char_info = char_info
            self._rebuild_select()

        def _rebuild_select(self):
            self.clear_items()
            conditions = self.char_info.get('conditions', {})
            options = []
            cond_display = {
                'afraid': 'Afraid',
                'angry': 'Angry',
                'guilty': 'Guilty',
                'hopeless': 'Hopeless',
                'insecure': 'Insecure',
                'damaged': 'Damaged',
            }
            for cond_key, cond_name in cond_display.items():
                is_marked = conditions.get(cond_key, False)
                status = '\u274C Marked' if is_marked else '\u2705 Clear'
                options.append(discord.SelectOption(
                    label=f"{status} {cond_name}",
                    value=cond_key,
                    description='Clear this condition' if is_marked else 'Mark this condition',
                ))
            select = discord.ui.Select(placeholder='Toggle a condition', options=options)
            select.callback = self.select_callback
            self.add_item(select)

        async def select_callback(self, select_interaction: discord.Interaction):
            if select_interaction.user.id != self.original_interaction.user.id:
                await select_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            condition = select_interaction.data['values'][0]
            from playbook_interactions import invert_condition_slash, build_conditions_embed
            is_marked = self.char_info.get('conditions', {}).get(condition, False)
            what = 'clear' if is_marked else 'mark'
            public_result = invert_condition_slash(select_interaction, 'en', condition, what)
            key = f'{getattr(select_interaction.channel, "id", getattr(select_interaction, "channel_id", None))}/{select_interaction.user.id}'
            self.char_info = info_from_s3(key, get_s3_client())
            self._rebuild_select()
            updated_embed = build_conditions_embed(self.char_info)
            await select_interaction.response.edit_message(embed=updated_embed, view=self)
            await select_interaction.followup.send(public_result)

    class MovesView(discord.ui.View):
        def __init__(self, original_interaction, char_info, all_moves):
            super().__init__()
            self.original_interaction = original_interaction
            self.char_info = char_info
            self.all_moves = all_moves
            self._rebuild_select()

        def _rebuild_select(self):
            self.clear_items()
            options = []
            for char_move in self.char_info.get('moves', [])[:25]:
                move_data = next((mv for mv in self.all_moves if str(mv['id']) == str(char_move.get('id'))), None)
                if move_data:
                    picked = char_move.get('picked', False)
                    status = '\u2705' if picked else '\u2b1c'
                    move_name = move_data.get('capital', f"Move {char_move.get('id')}")
                    label = f"{status} {move_name}"[:100]
                    options.append(discord.SelectOption(
                        label=label,
                        value=str(char_move.get('id')),
                        description=('Remove' if picked else 'Pick') + ' this move',
                    ))
            if not options:
                options = [discord.SelectOption(label='No moves on your sheet', value='none')]
            select = discord.ui.Select(placeholder='Toggle a move on or off', options=options)
            select.callback = self.select_callback
            self.add_item(select)

        async def select_callback(self, select_interaction: discord.Interaction):
            if select_interaction.user.id != self.original_interaction.user.id:
                await select_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            move_id = select_interaction.data['values'][0]
            if move_id == 'none':
                await select_interaction.response.send_message('No moves available.', ephemeral=True)
                return
            from playbook_interactions import toggle_move_picked, build_moves_embed
            move_entry = next((m for m in self.char_info.get('moves', []) if str(m.get('id')) == move_id), None)
            new_picked = not move_entry.get('picked', False) if move_entry else True
            public_result = toggle_move_picked(select_interaction, move_id, new_picked)
            key = f'{getattr(select_interaction.channel, "id", getattr(select_interaction, "channel_id", None))}/{select_interaction.user.id}'
            self.char_info = info_from_s3(key, get_s3_client())
            self._rebuild_select()
            updated_embed = build_moves_embed(self.char_info, self.all_moves)
            await select_interaction.response.edit_message(embed=updated_embed, view=self)
            await select_interaction.followup.send(public_result)

    class LabelsView(discord.ui.View):
        def __init__(self, original_interaction, char_info):
            super().__init__()
            self.original_interaction = original_interaction
            self.char_info = char_info
            self.label_up = None
            self.label_down = None
            self._rebuild_view()

        def _get_label_options(self, direction):
            from constants import MAX_LABEL_VALUE, MIN_LABEL_VALUE
            labels = self.char_info.get('labels', {})
            options = []
            label_order = ['danger', 'freak', 'superior', 'savior', 'mundane', 'soldier']
            for label_key in label_order:
                if label_key in labels:
                    label = labels[label_key]
                    value = label.get('value', 0)
                    locked = label.get('locked', False)
                    name = label_key.capitalize()
                    can_shift = not locked
                    if direction == 'up':
                        can_shift = can_shift and value < MAX_LABEL_VALUE
                        reason = 'at max' if value >= MAX_LABEL_VALUE else ('locked' if locked else '')
                    else:
                        can_shift = can_shift and value > MIN_LABEL_VALUE
                        reason = 'at min' if value <= MIN_LABEL_VALUE else ('locked' if locked else '')
                    description = f'Value: {value}' + (f' ({reason})' if reason else '')
                    options.append(discord.SelectOption(
                        label=f"{name}: {value}{' 🔒' if locked else ''}",
                        value=label_key,
                        description=description,
                        default=(direction == 'up' and self.label_up == label_key) or (direction == 'down' and self.label_down == label_key),
                    ))
            return options

        def _rebuild_view(self):
            self.clear_items()
            increase_options = self._get_label_options('up')
            increase_select = discord.ui.Select(
                placeholder='Label to increase',
                options=increase_options,
                custom_id='label_up',
                row=1
            )
            increase_select.callback = self.select_callback
            self.add_item(increase_select)
            decrease_options = self._get_label_options('down')
            decrease_select = discord.ui.Select(
                placeholder='Label to decrease',
                options=decrease_options,
                custom_id='label_down',
                row=2
            )
            decrease_select.callback = self.select_callback
            self.add_item(decrease_select)
            apply_button = discord.ui.Button(
                label='Apply Shift',
                style=discord.ButtonStyle.primary,
                custom_id='apply_shift',
                row=3
            )
            apply_button.callback = self.apply_callback
            self.add_item(apply_button)

        async def select_callback(self, select_interaction: discord.Interaction):
            if select_interaction.user.id != self.original_interaction.user.id:
                await select_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            custom_id = select_interaction.data['custom_id']
            selected_value = select_interaction.data['values'][0]
            if custom_id == 'label_up':
                self.label_up = selected_value
            elif custom_id == 'label_down':
                self.label_down = selected_value
            self._rebuild_view()
            await select_interaction.response.edit_message(view=self)

        async def apply_callback(self, button_interaction: discord.Interaction):
            if button_interaction.user.id != self.original_interaction.user.id:
                await button_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            if not self.label_up or not self.label_down:
                await button_interaction.response.send_message('Please select both a label to increase and a label to decrease.', ephemeral=True)
                return
            if self.label_up == self.label_down:
                await button_interaction.response.send_message('You must select different labels to increase and decrease.', ephemeral=True)
                return
            from playbook_interactions import edit_labels_slash, build_labels_embed
            public_result = edit_labels_slash(button_interaction, 'en', self.label_up, self.label_down)
            if 'cannot' in public_result.lower() or 'not' in public_result.lower() and 'different' in public_result.lower():
                await button_interaction.response.send_message(public_result, ephemeral=True)
                return
            key = f'{getattr(button_interaction.channel, "id", getattr(button_interaction, "channel_id", None))}/{button_interaction.user.id}'
            self.char_info = info_from_s3(key, get_s3_client())
            updated_embed = build_labels_embed(self.char_info)
            await button_interaction.response.edit_message(embed=updated_embed, view=self)
            await button_interaction.followup.send(public_result)

    class AdvancementsView(discord.ui.View):
        def __init__(self, original_interaction, char_info):
            super().__init__()
            self.original_interaction = original_interaction
            self.char_info = char_info
            self._rebuild_select()

        def _rebuild_select(self):
            self.clear_items()
            from language_handler import get_translation
            advancements = self.char_info.get('advancement', {})
            options = []
            for category in ['basic', 'advanced']:
                adv_list = advancements.get(category, {})
                for adv_key, adv_data in adv_list.items():
                    taken = adv_data.get('taken', False)
                    description = adv_data.get('description', '')
                    adv_text = (get_translation('en', f'playbooks.advances.{description}') if description else None) or adv_key
                    label = f"{'✅' if taken else '⬜'} {adv_text}"[:100]
                    options.append(discord.SelectOption(
                        label=label,
                        value=f"{category}:{adv_key}",
                        description='Untake' if taken else 'Take this advancement',
                    ))
            if not options:
                options = [discord.SelectOption(label='No advancements found', value='none')]
            select = discord.ui.Select(placeholder='Toggle an advancement', options=options)
            select.callback = self.select_callback
            self.add_item(select)

        async def select_callback(self, select_interaction: discord.Interaction):
            if select_interaction.user.id != self.original_interaction.user.id:
                await select_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            value = select_interaction.data['values'][0]
            if value == 'none':
                await select_interaction.response.send_message('No advancements available.', ephemeral=True)
                return
            category, adv_key = value.split(':', 1)

            # Check if this is a special advancement being taken
            from playbook_interactions import get_advancement_description, is_special_advancement
            adv_description = get_advancement_description(self.char_info, adv_key)
            advancements = self.char_info.get('advancement', {})
            adv_data = None
            for cat in ['basic', 'advanced']:
                if cat in advancements and adv_key in advancements[cat]:
                    adv_data = advancements[cat][adv_key]
                    break

            is_taken = adv_data.get('taken', False) if adv_data else False

            # If it's a special advancement being taken (not untaken), spawn special UI
            if not is_taken and adv_description and is_special_advancement(adv_description):
                if adv_description == 'lock':
                    view = LockLabelAdvancementView(self.original_interaction, self.char_info, adv_key)
                    await select_interaction.response.send_message('Select a label to lock and a label to add +1 to:', view=view, ephemeral=True)
                    return
                elif adv_description == 'lockSoldier':
                    view = SingleLabelAdvancementView(self.original_interaction, self.char_info, adv_key, 'lockSoldier')
                    await select_interaction.response.send_message('Your **Soldier** label will be locked. Select a label to add +1 to:', view=view, ephemeral=True)
                    return
                elif adv_description == 'mentorLabel':
                    view = SingleLabelAdvancementView(self.original_interaction, self.char_info, adv_key, 'mentorLabel')
                    await select_interaction.response.send_message('Select the Label your mentor embodies or denies to add +2 to (must be +1 or lower):', view=view, ephemeral=True)
                    return
                elif adv_description == 'maskLabel':
                    view = SingleLabelAdvancementView(self.original_interaction, self.char_info, adv_key, 'maskLabel')
                    await select_interaction.response.send_message("Select your new mask's Label (it will also receive +1):", view=view, ephemeral=True)
                    return
                elif adv_description == 'rearrange':
                    view = RearrangeLabelsAdvancementView(self.original_interaction, self.char_info, adv_key)
                    await select_interaction.response.send_message('First, use the label shifting tools to rearrange your labels as desired. Then select which label gets the +1 bonus:', view=view, ephemeral=True)
                    return
                elif adv_description == 'loseInfluence':
                    view = LoseInfluenceAdvancementView(self.original_interaction, self.char_info, adv_key)
                    await select_interaction.response.send_message('Select a label to add +1 to:', view=view, ephemeral=True)
                    return
                elif adv_description == 'plusOne':
                    view = PlusOneTwoLabelsAdvancementView(self.original_interaction, self.char_info, adv_key)
                    await select_interaction.response.send_message('Select two different labels to add +1 to:', view=view, ephemeral=True)
                    return
                elif adv_description == 'moreRoles':
                    view = MultiPickPlaybookFeatureView(self.original_interaction, self.char_info, adv_key, 'moreRoles')
                    await select_interaction.response.send_message("Choose up to 2 new roles for The Bull's Heart:", view=view, ephemeral=True)
                    return
                elif adv_description == 'flares':
                    view = MultiPickPlaybookFeatureView(self.original_interaction, self.char_info, adv_key, 'flares')
                    await select_interaction.response.send_message('Choose up to 3 new Nova flares to unlock:', view=view, ephemeral=True)
                    return
                elif adv_description == 'resources':
                    view = MultiPickPlaybookFeatureView(self.original_interaction, self.char_info, adv_key, 'resources')
                    await select_interaction.response.send_message('Choose up to 4 new resources from your mentor:', view=view, ephemeral=True)
                    return
                elif adv_description == 'moveYouPlaybook':
                    view = AddOwnPlaybookMoveAdvancementView(self.original_interaction, self.char_info, adv_key)
                    await select_interaction.response.send_message('Select a move from your playbook to add:', view=view, ephemeral=True)
                    return
                elif adv_description == 'moveOtherPlaybook':
                    view = AddOtherPlaybookMoveAdvancementView(self.original_interaction, self.char_info, adv_key)
                    await select_interaction.response.send_message('First select a playbook, then choose a move to add:', view=view, ephemeral=True)
                    return
                elif adv_description == 'adult':
                    view = AddAdultMoveAdvancementView(self.original_interaction, self.char_info, adv_key)
                    await select_interaction.response.send_message('Select an adult move to add:', view=view, ephemeral=True)
                    return

            # Normal advancement toggle
            from playbook_interactions import toggle_advancement_slash, build_advancements_embed
            public_result = toggle_advancement_slash(select_interaction, 'en', adv_key)
            key = f'{getattr(select_interaction.channel, "id", getattr(select_interaction, "channel_id", None))}/{select_interaction.user.id}'
            self.char_info = info_from_s3(key, get_s3_client())
            self._rebuild_select()
            updated_embed = build_advancements_embed(self.char_info)
            await select_interaction.response.edit_message(embed=updated_embed, view=self)
            await select_interaction.followup.send(public_result)

    class LockLabelAdvancementView(discord.ui.View):
        def __init__(self, original_interaction, char_info, adv_key):
            super().__init__()
            self.original_interaction = original_interaction
            self.char_info = char_info
            self.adv_key = adv_key
            self.lock_label = None
            self.add_label = None
            self._rebuild_view()

        def _rebuild_view(self):
            self.clear_items()
            labels = self.char_info.get('labels', {})
            label_order = ['danger', 'freak', 'superior', 'savior', 'mundane', 'soldier']

            lock_options = []
            for label_key in label_order:
                if label_key in labels:
                    label = labels[label_key]
                    if not label.get('locked', False):
                        lock_options.append(discord.SelectOption(
                            label=f"{label_key.capitalize()} (current: {label.get('value', 0)})",
                            value=label_key,
                        ))

            if not lock_options:
                lock_options = [discord.SelectOption(label='No unlockable labels', value='none')]
            lock_select = discord.ui.Select(placeholder='Label to lock', options=lock_options, custom_id='lock_label', row=0)
            lock_select.callback = self.select_callback
            self.add_item(lock_select)

            add_options = []
            for label_key in label_order:
                if label_key in labels:
                    label = labels[label_key]
                    value = label.get('value', 0)
                    if value < 3:
                        add_options.append(discord.SelectOption(
                            label=f"{label_key.capitalize()} (current: {value})",
                            value=label_key,
                        ))

            if not add_options:
                add_options = [discord.SelectOption(label='No labels can be increased', value='none')]
            add_select = discord.ui.Select(placeholder='Label for +1', options=add_options, custom_id='add_label', row=1)
            add_select.callback = self.select_callback
            self.add_item(add_select)

            confirm_btn = discord.ui.Button(label='Confirm', style=discord.ButtonStyle.primary, custom_id='confirm', row=2)
            confirm_btn.callback = self.confirm_callback
            self.add_item(confirm_btn)

            cancel_btn = discord.ui.Button(label='Cancel', style=discord.ButtonStyle.secondary, custom_id='cancel', row=2)
            cancel_btn.callback = self.cancel_callback
            self.add_item(cancel_btn)

        async def select_callback(self, select_interaction: discord.Interaction):
            if select_interaction.user.id != self.original_interaction.user.id:
                await select_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            custom_id = select_interaction.data['custom_id']
            value = select_interaction.data['values'][0]
            if custom_id == 'lock_label':
                self.lock_label = value
            elif custom_id == 'add_label':
                self.add_label = value
            self._rebuild_view()
            await select_interaction.response.edit_message(view=self)

        async def confirm_callback(self, button_interaction: discord.Interaction):
            if button_interaction.user.id != self.original_interaction.user.id:
                await button_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            if not self.lock_label or not self.add_label:
                await button_interaction.response.send_message('Please select both a label to lock and a label to add +1 to.', ephemeral=True)
                return

            from playbook_interactions import apply_lock_advancement, toggle_advancement_slash

            public_result = apply_lock_advancement(button_interaction, 'en', self.lock_label, self.add_label)
            toggle_result = toggle_advancement_slash(button_interaction, 'en', self.adv_key)

            await button_interaction.response.edit_message(content=f"{public_result}\nAdvancement marked as taken.", view=None, embed=None)
            await button_interaction.followup.send(f"{toggle_result}\n{public_result}")

        async def cancel_callback(self, button_interaction: discord.Interaction):
            if button_interaction.user.id != self.original_interaction.user.id:
                await button_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            await button_interaction.response.edit_message(content='Advancement cancelled.', view=None, embed=None)

    class RearrangeLabelsAdvancementView(discord.ui.View):
        def __init__(self, original_interaction, char_info, adv_key):
            super().__init__()
            self.original_interaction = original_interaction
            self.char_info = char_info
            self.adv_key = adv_key
            self.add_label = None
            self._rebuild_view()

        def _rebuild_view(self):
            self.clear_items()
            labels = self.char_info.get('labels', {})
            label_order = ['danger', 'freak', 'superior', 'savior', 'mundane', 'soldier']

            add_options = []
            for label_key in label_order:
                if label_key in labels:
                    label = labels[label_key]
                    value = label.get('value', 0)
                    if value < 3:
                        add_options.append(discord.SelectOption(
                            label=f"{label_key.capitalize()} (current: {value})",
                            value=label_key,
                        ))

            if not add_options:
                add_options = [discord.SelectOption(label='No labels can be increased', value='none')]
            add_select = discord.ui.Select(placeholder='Label for +1 bonus', options=add_options, custom_id='add_label', row=0)
            add_select.callback = self.select_callback
            self.add_item(add_select)

            confirm_btn = discord.ui.Button(label='Confirm +1 Bonus', style=discord.ButtonStyle.primary, custom_id='confirm', row=1)
            confirm_btn.callback = self.confirm_callback
            self.add_item(confirm_btn)

            cancel_btn = discord.ui.Button(label='Cancel', style=discord.ButtonStyle.secondary, custom_id='cancel', row=1)
            cancel_btn.callback = self.cancel_callback
            self.add_item(cancel_btn)

            shift_btn = discord.ui.Button(label='Open Label Shifter First', style=discord.ButtonStyle.secondary, custom_id='shift', row=2)
            shift_btn.callback = self.shift_callback
            self.add_item(shift_btn)

        async def select_callback(self, select_interaction: discord.Interaction):
            if select_interaction.user.id != self.original_interaction.user.id:
                await select_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            self.add_label = select_interaction.data['values'][0]
            self._rebuild_view()
            await select_interaction.response.edit_message(view=self)

        async def shift_callback(self, button_interaction: discord.Interaction):
            if button_interaction.user.id != self.original_interaction.user.id:
                await button_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            from playbook_interactions import build_labels_embed
            embed = build_labels_embed(self.char_info)
            await button_interaction.response.send_message('Use this to rearrange your labels (keeping the same total sum):', embed=embed, view=LabelsView(self.original_interaction, self.char_info), ephemeral=True)

        async def confirm_callback(self, button_interaction: discord.Interaction):
            if button_interaction.user.id != self.original_interaction.user.id:
                await button_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            if not self.add_label or self.add_label == 'none':
                await button_interaction.response.send_message('Please select a label to add +1 to.', ephemeral=True)
                return

            from playbook_interactions import apply_rearrange_advancement, toggle_advancement_slash

            public_result = apply_rearrange_advancement(button_interaction, 'en', self.add_label)
            toggle_result = toggle_advancement_slash(button_interaction, 'en', self.adv_key)

            await button_interaction.response.edit_message(content=f"{public_result}\nAdvancement marked as taken.", view=None, embed=None)
            await button_interaction.followup.send(f"{toggle_result}\n{public_result}")

        async def cancel_callback(self, button_interaction: discord.Interaction):
            if button_interaction.user.id != self.original_interaction.user.id:
                await button_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            await button_interaction.response.edit_message(content='Advancement cancelled.', view=None, embed=None)

    class LoseInfluenceAdvancementView(discord.ui.View):
        def __init__(self, original_interaction, char_info, adv_key):
            super().__init__()
            self.original_interaction = original_interaction
            self.char_info = char_info
            self.adv_key = adv_key
            self.add_label = None
            self._rebuild_view()

        def _rebuild_view(self):
            self.clear_items()
            labels = self.char_info.get('labels', {})
            label_order = ['danger', 'freak', 'superior', 'savior', 'mundane', 'soldier']

            add_options = []
            for label_key in label_order:
                if label_key in labels:
                    label = labels[label_key]
                    value = label.get('value', 0)
                    if value < 3:
                        add_options.append(discord.SelectOption(
                            label=f"{label_key.capitalize()} (current: {value})",
                            value=label_key,
                        ))

            if not add_options:
                add_options = [discord.SelectOption(label='No labels can be increased', value='none')]
            add_select = discord.ui.Select(placeholder='Label for +1', options=add_options, custom_id='add_label', row=0)
            add_select.callback = self.select_callback
            self.add_item(add_select)

            confirm_btn = discord.ui.Button(label='Confirm', style=discord.ButtonStyle.primary, custom_id='confirm', row=1)
            confirm_btn.callback = self.confirm_callback
            self.add_item(confirm_btn)

            cancel_btn = discord.ui.Button(label='Cancel', style=discord.ButtonStyle.secondary, custom_id='cancel', row=1)
            cancel_btn.callback = self.cancel_callback
            self.add_item(cancel_btn)

        async def select_callback(self, select_interaction: discord.Interaction):
            if select_interaction.user.id != self.original_interaction.user.id:
                await select_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            self.add_label = select_interaction.data['values'][0]
            self._rebuild_view()
            await select_interaction.response.edit_message(view=self)

        async def confirm_callback(self, button_interaction: discord.Interaction):
            if button_interaction.user.id != self.original_interaction.user.id:
                await button_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            if not self.add_label or self.add_label == 'none':
                await button_interaction.response.send_message('Please select a label to add +1 to.', ephemeral=True)
                return

            from playbook_interactions import apply_rearrange_advancement, toggle_advancement_slash

            public_result = apply_rearrange_advancement(button_interaction, 'en', self.add_label)
            toggle_result = toggle_advancement_slash(button_interaction, 'en', self.adv_key)

            await button_interaction.response.edit_message(content=f"{public_result}\nAdvancement marked as taken.", view=None, embed=None)
            await button_interaction.followup.send(f"{toggle_result}\n{public_result}")

        async def cancel_callback(self, button_interaction: discord.Interaction):
            if button_interaction.user.id != self.original_interaction.user.id:
                await button_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            await button_interaction.response.edit_message(content='Advancement cancelled.', view=None, embed=None)

    class PlusOneTwoLabelsAdvancementView(discord.ui.View):
        def __init__(self, original_interaction, char_info, adv_key):
            super().__init__()
            self.original_interaction = original_interaction
            self.char_info = char_info
            self.adv_key = adv_key
            self.label1 = None
            self.label2 = None
            self._rebuild_view()

        def _build_label_options(self, selected_key):
            labels = self.char_info.get('labels', {})
            label_order = ['danger', 'freak', 'superior', 'savior', 'mundane', 'soldier']
            options = []
            for label_key in label_order:
                if label_key in labels:
                    value = labels[label_key].get('value', 0)
                    if value < 3:
                        options.append(discord.SelectOption(
                            label=f"{label_key.capitalize()} (current: {value})",
                            value=label_key,
                            default=(selected_key == label_key),
                        ))
            if not options:
                options = [discord.SelectOption(label='No labels can be increased', value='none')]
            return options

        def _rebuild_view(self):
            self.clear_items()
            select1 = discord.ui.Select(
                placeholder='First label for +1',
                options=self._build_label_options(self.label1),
                custom_id='plus_one_label_1',
                row=0,
            )
            select1.callback = self.select_callback
            self.add_item(select1)

            select2 = discord.ui.Select(
                placeholder='Second label for +1',
                options=self._build_label_options(self.label2),
                custom_id='plus_one_label_2',
                row=1,
            )
            select2.callback = self.select_callback
            self.add_item(select2)

            confirm_btn = discord.ui.Button(label='Confirm', style=discord.ButtonStyle.primary, custom_id='confirm', row=2)
            confirm_btn.callback = self.confirm_callback
            self.add_item(confirm_btn)

            cancel_btn = discord.ui.Button(label='Cancel', style=discord.ButtonStyle.secondary, custom_id='cancel', row=2)
            cancel_btn.callback = self.cancel_callback
            self.add_item(cancel_btn)

        async def select_callback(self, select_interaction: discord.Interaction):
            if select_interaction.user.id != self.original_interaction.user.id:
                await select_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            custom_id = select_interaction.data['custom_id']
            value = select_interaction.data['values'][0]
            if custom_id == 'plus_one_label_1':
                self.label1 = value
            elif custom_id == 'plus_one_label_2':
                self.label2 = value
            self._rebuild_view()
            await select_interaction.response.edit_message(view=self)

        async def confirm_callback(self, button_interaction: discord.Interaction):
            if button_interaction.user.id != self.original_interaction.user.id:
                await button_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            if not self.label1 or self.label1 == 'none' or not self.label2 or self.label2 == 'none':
                await button_interaction.response.send_message('Please select two labels to add +1 to.', ephemeral=True)
                return
            if self.label1 == self.label2:
                await button_interaction.response.send_message('Please select two different labels.', ephemeral=True)
                return

            from playbook_interactions import apply_plus_one_two_labels_advancement, toggle_advancement_slash

            public_result = apply_plus_one_two_labels_advancement(button_interaction, 'en', self.label1, self.label2)
            toggle_result = toggle_advancement_slash(button_interaction, 'en', self.adv_key)

            await button_interaction.response.edit_message(content=f"{public_result}\nAdvancement marked as taken.", view=None, embed=None)
            await button_interaction.followup.send(f"{toggle_result}\n{public_result}")

        async def cancel_callback(self, button_interaction: discord.Interaction):
            if button_interaction.user.id != self.original_interaction.user.id:
                await button_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            await button_interaction.response.edit_message(content='Advancement cancelled.', view=None, embed=None)

    class SingleLabelAdvancementView(discord.ui.View):
        def __init__(self, original_interaction, char_info, adv_key, mode):
            super().__init__()
            self.original_interaction = original_interaction
            self.char_info = char_info
            self.adv_key = adv_key
            self.mode = mode  # 'lockSoldier', 'mentorLabel', 'maskLabel'
            self.selected_label = None
            self._rebuild_view()

        def _rebuild_view(self):
            self.clear_items()
            labels = self.char_info.get('labels', {})
            label_order = ['danger', 'freak', 'superior', 'savior', 'mundane', 'soldier']
            max_allowed = 1 if self.mode == 'mentorLabel' else 2
            current_mask = self.char_info.get('maskLabel', '') if self.mode == 'maskLabel' else ''

            options = []
            for label_key in label_order:
                if label_key in labels:
                    if current_mask and label_key == current_mask:
                        continue
                    value = labels[label_key].get('value', 0)
                    if value <= max_allowed:
                        options.append(discord.SelectOption(
                            label=f"{label_key.capitalize()} (current: {value})",
                            value=label_key,
                            default=(self.selected_label == label_key),
                        ))

            placeholders = {
                'lockSoldier': 'Label for +1 (Soldier will be locked)',
                'mentorLabel': 'Mentor label for +2',
                'maskLabel': 'New mask Label (+1)',
            }
            if not options:
                options = [discord.SelectOption(label='No eligible labels available', value='none')]

            select = discord.ui.Select(
                placeholder=placeholders.get(self.mode, 'Select a label'),
                options=options,
                custom_id=f'single_label_{self.mode}',
                row=0,
            )
            select.callback = self.select_callback
            self.add_item(select)

            confirm_btn = discord.ui.Button(label='Confirm', style=discord.ButtonStyle.primary, custom_id='confirm', row=1)
            confirm_btn.callback = self.confirm_callback
            self.add_item(confirm_btn)

            cancel_btn = discord.ui.Button(label='Cancel', style=discord.ButtonStyle.secondary, custom_id='cancel', row=1)
            cancel_btn.callback = self.cancel_callback
            self.add_item(cancel_btn)

        async def select_callback(self, select_interaction: discord.Interaction):
            if select_interaction.user.id != self.original_interaction.user.id:
                await select_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            self.selected_label = select_interaction.data['values'][0]
            self._rebuild_view()
            await select_interaction.response.edit_message(view=self)

        async def confirm_callback(self, button_interaction: discord.Interaction):
            if button_interaction.user.id != self.original_interaction.user.id:
                await button_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            if not self.selected_label or self.selected_label == 'none':
                await button_interaction.response.send_message('Please select a label.', ephemeral=True)
                return

            from playbook_interactions import (
                apply_lock_soldier_advancement,
                apply_mentor_label_advancement,
                apply_mask_label_advancement,
                toggle_advancement_slash,
            )
            appliers = {
                'lockSoldier': apply_lock_soldier_advancement,
                'mentorLabel': apply_mentor_label_advancement,
                'maskLabel': apply_mask_label_advancement,
            }
            public_result = appliers[self.mode](button_interaction, 'en', self.selected_label)
            toggle_result = toggle_advancement_slash(button_interaction, 'en', self.adv_key)

            await button_interaction.response.edit_message(content=f"{public_result}\nAdvancement marked as taken.", view=None, embed=None)
            await button_interaction.followup.send(f"{toggle_result}\n{public_result}")

        async def cancel_callback(self, button_interaction: discord.Interaction):
            if button_interaction.user.id != self.original_interaction.user.id:
                await button_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            await button_interaction.response.edit_message(content='Advancement cancelled.', view=None, embed=None)

    class MultiPickPlaybookFeatureView(discord.ui.View):
        def __init__(self, original_interaction, char_info, adv_key, mode):
            super().__init__()
            self.original_interaction = original_interaction
            self.char_info = char_info
            self.adv_key = adv_key
            self.mode = mode  # 'moreRoles', 'flares', 'resources'
            self.selected_values = []
            self._rebuild_view()

        def _get_available_options(self):
            from language_handler import get_translation
            if self.mode == 'moreRoles':
                existing = self.char_info.get('heart', {}).get('roles', {})
                titles = get_translation('en', 'playbooks.bull.roles.titles') or {}
                keys = ['defender', 'friend', 'listener', 'enabler']
                return [(k, titles.get(k, k.capitalize())) for k in keys if not existing.get(k, False)], 2, 'Select up to 2 Bull roles'
            elif self.mode == 'flares':
                existing = self.char_info.get('flares', {})
                names = get_translation('en', 'playbooks.nova.names') or {}
                keys = ['storm', 'shield', 'constructs', 'moat', 'worship', 'move', 'boost', 'overcharge', 'elemental', 'snatch']
                return [(k, names.get(k, k.capitalize())) for k in keys if not existing.get(k, False)], 3, 'Select up to 3 Nova flares'
            else:  # resources
                existing = self.char_info.get('mentor', {}).get('resources', {})
                names = get_translation('en', 'playbooks.protege.resources') or {}
                keys = ['base', 'vehicle', 'supercomputer', 'communicators', 'surveillance', 'identities', 'badges', 'chem', 'med', 'teleportal', 'weapon', 'security', 'robots']
                return [(k, names.get(k, k.capitalize()).capitalize()) for k in keys if not existing.get(k, False)], 4, 'Select up to 4 mentor resources'

        def _rebuild_view(self):
            self.clear_items()
            available, max_pick, placeholder = self._get_available_options()
            if not available:
                options = [discord.SelectOption(label='None remaining to unlock', value='none')]
                max_vals = 1
            else:
                options = [
                    discord.SelectOption(label=label[:100], value=key, default=(key in self.selected_values))
                    for key, label in available[:25]
                ]
                max_vals = min(max_pick, len(options))

            select = discord.ui.Select(
                placeholder=placeholder,
                options=options,
                min_values=1,
                max_values=max_vals,
                custom_id=f'multipick_{self.mode}',
                row=0,
            )
            select.callback = self.select_callback
            self.add_item(select)

            confirm_btn = discord.ui.Button(label='Confirm', style=discord.ButtonStyle.primary, custom_id='confirm', row=1)
            confirm_btn.callback = self.confirm_callback
            self.add_item(confirm_btn)

            cancel_btn = discord.ui.Button(label='Cancel', style=discord.ButtonStyle.secondary, custom_id='cancel', row=1)
            cancel_btn.callback = self.cancel_callback
            self.add_item(cancel_btn)

        async def select_callback(self, select_interaction: discord.Interaction):
            if select_interaction.user.id != self.original_interaction.user.id:
                await select_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            self.selected_values = [v for v in select_interaction.data['values'] if v != 'none']
            self._rebuild_view()
            await select_interaction.response.edit_message(view=self)

        async def confirm_callback(self, button_interaction: discord.Interaction):
            if button_interaction.user.id != self.original_interaction.user.id:
                await button_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            if not self.selected_values:
                await button_interaction.response.send_message('Please select at least one option first.', ephemeral=True)
                return

            from playbook_interactions import (
                apply_more_roles_advancement,
                apply_flares_advancement,
                apply_resources_advancement,
                toggle_advancement_slash,
            )
            appliers = {
                'moreRoles': apply_more_roles_advancement,
                'flares': apply_flares_advancement,
                'resources': apply_resources_advancement,
            }
            public_result = appliers[self.mode](button_interaction, 'en', self.selected_values)
            toggle_result = toggle_advancement_slash(button_interaction, 'en', self.adv_key)

            await button_interaction.response.edit_message(content=f"{public_result}\nAdvancement marked as taken.", view=None, embed=None)
            await button_interaction.followup.send(f"{toggle_result}\n{public_result}")

        async def cancel_callback(self, button_interaction: discord.Interaction):
            if button_interaction.user.id != self.original_interaction.user.id:
                await button_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            await button_interaction.response.edit_message(content='Advancement cancelled.', view=None, embed=None)

    class AddOwnPlaybookMoveAdvancementView(discord.ui.View):
        def __init__(self, original_interaction, char_info, adv_key):
            super().__init__()
            self.original_interaction = original_interaction
            self.char_info = char_info
            self.adv_key = adv_key
            self.selected_move = None
            self._rebuild_view()

        def _rebuild_view(self):
            self.clear_items()
            from utils import get_moves as get_moves_json_array
            all_moves = get_moves_json_array('en').get('moves', [])
            own_playbook = self.char_info.get('playbook', '')
            char_moves = self.char_info.get('moves', [])

            options = []
            for move in all_moves:
                if move.get('playbook') == own_playbook:
                    move_id = move.get('id')
                    char_move = next((m for m in char_moves if m.get('id') == move_id), None)
                    if char_move and not char_move.get('picked', False):
                        options.append(discord.SelectOption(
                            label=f"{move.get('capital', 'Unknown')}"[:100],
                            value=str(move_id),
                        ))

            if not options:
                options = [discord.SelectOption(label='No moves available to pick', value='none')]
            options = options[:25]  # Discord select limit
            select = discord.ui.Select(placeholder='Select a move to add', options=options, custom_id='pick_move', row=0)
            select.callback = self.select_callback
            self.add_item(select)

            confirm_btn = discord.ui.Button(label='Confirm', style=discord.ButtonStyle.primary, custom_id='confirm', row=1)
            confirm_btn.callback = self.confirm_callback
            self.add_item(confirm_btn)

            cancel_btn = discord.ui.Button(label='Cancel', style=discord.ButtonStyle.secondary, custom_id='cancel', row=1)
            cancel_btn.callback = self.cancel_callback
            self.add_item(cancel_btn)

        async def select_callback(self, select_interaction: discord.Interaction):
            if select_interaction.user.id != self.original_interaction.user.id:
                await select_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            self.selected_move = select_interaction.data['values'][0]
            self._rebuild_view()
            await select_interaction.response.edit_message(view=self)

        async def confirm_callback(self, button_interaction: discord.Interaction):
            if button_interaction.user.id != self.original_interaction.user.id:
                await button_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            if not self.selected_move or self.selected_move == 'none':
                await button_interaction.response.send_message('Please select a move.', ephemeral=True)
                return

            from playbook_interactions import apply_add_own_playbook_move, toggle_advancement_slash
            public_result = apply_add_own_playbook_move(button_interaction, 'en', int(self.selected_move))
            toggle_result = toggle_advancement_slash(button_interaction, 'en', self.adv_key)

            await button_interaction.response.edit_message(content=f"{public_result}\nAdvancement marked as taken.", view=None, embed=None)
            await button_interaction.followup.send(f"{toggle_result}\n{public_result}")

        async def cancel_callback(self, button_interaction: discord.Interaction):
            if button_interaction.user.id != self.original_interaction.user.id:
                await button_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            await button_interaction.response.edit_message(content='Advancement cancelled.', view=None, embed=None)

    class AddOtherPlaybookMoveAdvancementView(discord.ui.View):
        def __init__(self, original_interaction, char_info, adv_key):
            super().__init__()
            self.original_interaction = original_interaction
            self.char_info = char_info
            self.adv_key = adv_key
            self.selected_playbook = None
            self.selected_move = None
            self._rebuild_view()

        def _rebuild_view(self):
            self.clear_items()
            from utils import get_moves as get_moves_json_array
            all_moves = get_moves_json_array('en').get('moves', [])
            own_playbook = self.char_info.get('playbook', '')
            char_moves = self.char_info.get('moves', [])
            char_move_ids = {m.get('id') for m in char_moves}

            if not self.selected_playbook:
                # Step 1: pick a playbook
                playbooks = set()
                for move in all_moves:
                    pb = move.get('playbook', '')
                    if pb and pb != own_playbook and pb != 'basic' and pb != 'adult':
                        playbooks.add(pb)

                options = []
                for pb in sorted(playbooks)[:24]:  # Limit to 24, leave room for fallback
                    options.append(discord.SelectOption(label=pb.capitalize(), value=pb))

                if not options:
                    options = [discord.SelectOption(label='No other playbooks available', value='none')]
                select = discord.ui.Select(placeholder='Select a playbook', options=options, custom_id='pick_playbook', row=0)
                select.callback = self.select_callback
                self.add_item(select)
            else:
                # Step 2: pick a move from the selected playbook
                options = []
                for move in all_moves:
                    if move.get('playbook') == self.selected_playbook:
                        move_id = move.get('id')
                        if move_id not in char_move_ids:
                            options.append(discord.SelectOption(
                                label=f"{move.get('capital', 'Unknown')}"[:100],
                                value=str(move_id),
                            ))

                if not options:
                    options = [discord.SelectOption(label='No moves available from this playbook', value='none')]
                options = options[:25]  # Discord select limit
                select = discord.ui.Select(placeholder=f"Select a move from {self.selected_playbook.capitalize()}", options=options, custom_id='pick_move', row=0)
                select.callback = self.select_callback
                self.add_item(select)

            confirm_btn = discord.ui.Button(label='Confirm', style=discord.ButtonStyle.primary, custom_id='confirm', row=1)
            confirm_btn.callback = self.confirm_callback
            self.add_item(confirm_btn)

            cancel_btn = discord.ui.Button(label='Cancel', style=discord.ButtonStyle.secondary, custom_id='cancel', row=1)
            cancel_btn.callback = self.cancel_callback
            self.add_item(cancel_btn)

        async def select_callback(self, select_interaction: discord.Interaction):
            if select_interaction.user.id != self.original_interaction.user.id:
                await select_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            custom_id = select_interaction.data['custom_id']
            value = select_interaction.data['values'][0]
            if custom_id == 'pick_playbook':
                if value == 'none':
                    await select_interaction.response.send_message('No other playbooks available.', ephemeral=True)
                    return
                self.selected_playbook = value
            elif custom_id == 'pick_move':
                self.selected_move = value
            self._rebuild_view()
            await select_interaction.response.edit_message(view=self)

        async def confirm_callback(self, button_interaction: discord.Interaction):
            if button_interaction.user.id != self.original_interaction.user.id:
                await button_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            if not self.selected_move or self.selected_move == 'none':
                await button_interaction.response.send_message('Please select a move.', ephemeral=True)
                return

            from playbook_interactions import apply_add_other_playbook_move, toggle_advancement_slash
            public_result = apply_add_other_playbook_move(button_interaction, 'en', int(self.selected_move))
            toggle_result = toggle_advancement_slash(button_interaction, 'en', self.adv_key)

            await button_interaction.response.edit_message(content=f"{public_result}\nAdvancement marked as taken.", view=None, embed=None)
            await button_interaction.followup.send(f"{toggle_result}\n{public_result}")

        async def cancel_callback(self, button_interaction: discord.Interaction):
            if button_interaction.user.id != self.original_interaction.user.id:
                await button_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            await button_interaction.response.edit_message(content='Advancement cancelled.', view=None, embed=None)

    class AddAdultMoveAdvancementView(discord.ui.View):
        def __init__(self, original_interaction, char_info, adv_key):
            super().__init__()
            self.original_interaction = original_interaction
            self.char_info = char_info
            self.adv_key = adv_key
            self.selected_move = None
            self._rebuild_view()

        def _rebuild_view(self):
            self.clear_items()
            from utils import get_moves as get_moves_json_array
            all_moves = get_moves_json_array('en').get('moves', [])
            char_moves = self.char_info.get('moves', [])
            char_move_ids = {m.get('id') for m in char_moves}

            options = []
            for move in all_moves:
                if move.get('playbook') == 'adult':
                    move_id = move.get('id')
                    if move_id not in char_move_ids:
                        options.append(discord.SelectOption(
                            label=f"{move.get('capital', 'Unknown')}"[:100],
                            value=str(move_id),
                        ))

            if not options:
                options = [discord.SelectOption(label='No adult moves available', value='none')]
            options = options[:25]  # Discord select limit
            select = discord.ui.Select(placeholder='Select an adult move to add', options=options, custom_id='pick_move', row=0)
            select.callback = self.select_callback
            self.add_item(select)

            confirm_btn = discord.ui.Button(label='Confirm', style=discord.ButtonStyle.primary, custom_id='confirm', row=1)
            confirm_btn.callback = self.confirm_callback
            self.add_item(confirm_btn)

            cancel_btn = discord.ui.Button(label='Cancel', style=discord.ButtonStyle.secondary, custom_id='cancel', row=1)
            cancel_btn.callback = self.cancel_callback
            self.add_item(cancel_btn)

        async def select_callback(self, select_interaction: discord.Interaction):
            if select_interaction.user.id != self.original_interaction.user.id:
                await select_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            self.selected_move = select_interaction.data['values'][0]
            self._rebuild_view()
            await select_interaction.response.edit_message(view=self)

        async def confirm_callback(self, button_interaction: discord.Interaction):
            if button_interaction.user.id != self.original_interaction.user.id:
                await button_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            if not self.selected_move or self.selected_move == 'none':
                await button_interaction.response.send_message('Please select a move.', ephemeral=True)
                return

            from playbook_interactions import apply_add_adult_move, toggle_advancement_slash
            public_result = apply_add_adult_move(button_interaction, 'en', int(self.selected_move))
            toggle_result = toggle_advancement_slash(button_interaction, 'en', self.adv_key)

            await button_interaction.response.edit_message(content=f"{public_result}\nAdvancement marked as taken.", view=None, embed=None)
            await button_interaction.followup.send(f"{toggle_result}\n{public_result}")

        async def cancel_callback(self, button_interaction: discord.Interaction):
            if button_interaction.user.id != self.original_interaction.user.id:
                await button_interaction.response.send_message('This menu is not for you.', ephemeral=True)
                return
            await button_interaction.response.edit_message(content='Advancement cancelled.', view=None, embed=None)

    class MeDashboardView(discord.ui.View):
        def __init__(self, original_interaction):
            super().__init__(timeout=None)
            self.original_interaction = original_interaction

        @discord.ui.button(label="Print Character", style=discord.ButtonStyle.primary, custom_id="dashboard_print", row=0)
        async def print_character(self, interaction: discord.Interaction, _button: discord.ui.Button):
            if interaction.user.id != self.original_interaction.user.id:
                await interaction.response.send_message("This dashboard is not for you.", ephemeral=True)
                return
            from playbook_interactions import get_character_ctx, build_character_sheet_embed
            char_info = get_character_ctx(interaction)
            if not char_info:
                await interaction.response.send_message("You don't have a character in this channel.", ephemeral=True)
                return
            embed = build_character_sheet_embed(char_info, 'en')
            await interaction.response.send_message(embed=embed)

        @discord.ui.button(label="Show Labels", style=discord.ButtonStyle.secondary, custom_id="dashboard_labels", row=0)
        async def show_labels(self, interaction: discord.Interaction, _button: discord.ui.Button):
            if interaction.user.id != self.original_interaction.user.id:
                await interaction.response.send_message("This dashboard is not for you.", ephemeral=True)
                return
            from playbook_interactions import get_labels_slash, build_labels_embed
            char_info = get_labels_slash(interaction, 'en')
            if char_info is None:
                await interaction.response.send_message("I'm sorry but it appears you have no character created", ephemeral=True)
                return
            embed = build_labels_embed(char_info)
            await interaction.response.send_message(embed=embed, view=LabelsView(interaction, char_info), ephemeral=True)

        @discord.ui.button(label="Show Conditions", style=discord.ButtonStyle.secondary, custom_id="dashboard_conditions", row=0)
        async def show_conditions(self, interaction: discord.Interaction, _button: discord.ui.Button):
            if interaction.user.id != self.original_interaction.user.id:
                await interaction.response.send_message("This dashboard is not for you.", ephemeral=True)
                return
            from playbook_interactions import get_conditions_slash, build_conditions_embed
            char_info = get_conditions_slash(interaction, 'en')
            if char_info is None:
                await interaction.response.send_message("I'm sorry but it appears you have no character created", ephemeral=True)
                return
            embed = build_conditions_embed(char_info)
            await interaction.response.send_message(embed=embed, view=ConditionsView(interaction, char_info), ephemeral=True)

        @discord.ui.button(label="Show Advancements", style=discord.ButtonStyle.success, custom_id="dashboard_advancements", row=0)
        async def show_advancements(self, interaction: discord.Interaction, _button: discord.ui.Button):
            if interaction.user.id != self.original_interaction.user.id:
                await interaction.response.send_message("This dashboard is not for you.", ephemeral=True)
                return
            from playbook_interactions import get_advancements_slash, build_advancements_embed
            char_info = get_advancements_slash(interaction, 'en')
            if char_info is None:
                await interaction.response.send_message("I'm sorry but it appears you have no character created", ephemeral=True)
                return
            embed = build_advancements_embed(char_info)
            await interaction.response.send_message(embed=embed, view=AdvancementsView(interaction, char_info), ephemeral=True)

        @discord.ui.button(label="Show Moves", style=discord.ButtonStyle.secondary, custom_id="dashboard_moves", row=1)
        async def show_moves(self, interaction: discord.Interaction, _button: discord.ui.Button):
            if interaction.user.id != self.original_interaction.user.id:
                await interaction.response.send_message("This dashboard is not for you.", ephemeral=True)
                return
            from playbook_interactions import get_moves_slash, build_moves_embed
            char_info, all_moves = get_moves_slash(interaction, 'en')
            if char_info is None:
                await interaction.response.send_message(all_moves, ephemeral=True)
                return
            embed = build_moves_embed(char_info, all_moves)
            await interaction.response.send_message(embed=embed, view=MovesView(interaction, char_info, all_moves), ephemeral=True)

        @discord.ui.button(label="Toggle Influence", style=discord.ButtonStyle.secondary, custom_id="dashboard_influence", row=1)
        async def toggle_influence(self, interaction: discord.Interaction, _button: discord.ui.Button):
            if interaction.user.id != self.original_interaction.user.id:
                await interaction.response.send_message("This dashboard is not for you.", ephemeral=True)
                return
            from playbook_interactions import get_influence
            char_info = get_influence(interaction, 'en')
            if char_info in ["I'm sorry but it appears you have no character created", "No other players in the party."]:
                await interaction.response.send_message(char_info, ephemeral=True)
            elif len(char_info['influenceOver']) <= 1:
                await interaction.response.send_message("No other players in the party.", ephemeral=True)
            else:
                view = InfluenceView(interaction, char_info)
                await interaction.response.send_message("Toggle your influence over characters:", view=view, ephemeral=True)

    async def _send_me_dashboard(interaction: discord.Interaction):
        from playbook_interactions import get_character_ctx
        char_info = get_character_ctx(interaction)

        if not char_info:
            await interaction.response.send_message("You don't have a character in this channel.", ephemeral=True)
            return

        embed = discord.Embed(
            title=f"Dashboard: {char_info.get('characterName', 'Unknown Character')}",
            description=f"A {char_info.get('playbook', 'Unknown').capitalize()} played by {char_info.get('playerName', interaction.user.display_name)}",
            color=0x53B0B9
        )
        embed.add_field(name="Potential", value=f"{char_info.get('potential', 0)}/5", inline=False)
        embed.set_footer(text="Use the buttons below to interact with your character sheet.")

        view = MeDashboardView(interaction)
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

    @bot.tree.command(name="me", description="Retrieve character information via a Dashboard")
    async def me(interaction: discord.Interaction):
        logger.info(f"{interaction.guild}|{interaction.user.display_name}|Opened /me dashboard")
        await _send_me_dashboard(interaction)

    @bot.tree.command(name="stats", description="Bot Admin - Show usage stats across servers")
    async def stats(interaction: discord.Interaction):
        logger.info(f"{interaction.guild}|{interaction.user.display_name}|Opened /stats dashboard")
        # Ensure we only allow admin/owner usage or restrict to people who need it.
        # But as per request, just making a lightweight low-overhead dashboard.

        # Calculate metrics by scanning the TOP_DIR quickly
        total_guilds = len(bot.guilds)
        total_users_bot_sees = len(bot.users)

        total_channels_with_data = 0
        total_characters = 0

        if os.path.exists(TOP_DIR):
            for entry in os.listdir(TOP_DIR):
                channel_path = os.path.join(TOP_DIR, entry)
                if os.path.isdir(channel_path):
                    total_channels_with_data += 1
                    # count .json files inside it
                    json_files = [f for f in os.listdir(channel_path) if f.endswith(".json")]
                    # exclude settings.json from character count
                    char_files = [f for f in json_files if f != "settings.json"]
                    total_characters += len(char_files)

        embed = discord.Embed(
            title="Maddie Stats Dashboard",
            description="Quick overview of Maddie's usage and resources.",
            color=0x53B0B9
        )
        
        embed.add_field(name="Servers (Guilds)", value=str(total_guilds), inline=True)
        embed.add_field(name="Visible Users", value=str(total_users_bot_sees), inline=True)
        embed.add_field(name="\u200b", value="\u200b", inline=True) # spacer
        
        embed.add_field(name="Active Channels", value=str(total_channels_with_data), inline=True)
        embed.add_field(name="Characters Created", value=str(total_characters), inline=True)

        # Get very basic memory usage info natively in python, since it's a 1GB google cloud device.
        try:
            import resource
        except ImportError:
            # resource module is Unix only
            embed.set_footer(text="Memory footprint: Unavailable on this OS")
        else:
            usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            # ru_maxrss is kilobytes on Linux
            memory_mb = usage / 1024.0
            embed.set_footer(text=f"Memory footprint: {memory_mb:.2f} MB")

        await interaction.response.send_message(embed=embed, ephemeral=True)


    class BattleView(discord.ui.View):
        def __init__(self, interaction: discord.Interaction, team_stat, embed):
            super().__init__(timeout=None)
            self.original_interaction = interaction
            self.team_stat = team_stat
            self.embed = embed

            self.button_states = {
                "add_2_team": False,
                "leader_influence": False,
                "same_purpose": False,
                "mistrust": False,
                "ill_prepared": False
            }
            self.update_buttons()

        def update_buttons(self):
            self.clear_items()
            
            b1 = discord.ui.Button(style=discord.ButtonStyle.blurple if not self.button_states["add_2_team"] else discord.ButtonStyle.gray, label="Add 2 Team", custom_id="add_2_team")
            b2 = discord.ui.Button(style=discord.ButtonStyle.green if not self.button_states["leader_influence"] else discord.ButtonStyle.gray, label="Leader has influence?", custom_id="leader_influence")
            b3 = discord.ui.Button(style=discord.ButtonStyle.green if not self.button_states["same_purpose"] else discord.ButtonStyle.gray, label="Same purpose?", custom_id="same_purpose")
            b4 = discord.ui.Button(style=discord.ButtonStyle.red if not self.button_states["mistrust"] else discord.ButtonStyle.gray, label="Mistrust leader or team?", custom_id="mistrust")
            b5 = discord.ui.Button(style=discord.ButtonStyle.red if not self.button_states["ill_prepared"] else discord.ButtonStyle.gray, label="Ill-prepared/off balance?", custom_id="ill_prepared")

            for b in [b1, b2, b3, b4, b5]:
                b.callback = self.make_callback(b.custom_id)
                self.add_item(b)

        def make_callback(self, custom_id):
            async def callback(interaction: discord.Interaction):
                self.button_states[custom_id] = not self.button_states[custom_id]
                prev_team = self.team_stat

                if custom_id == "add_2_team":
                    self.team_stat = team_slash(interaction, 'en', 'increase_twice') if self.button_states[custom_id] else None
                elif custom_id == "leader_influence":
                    self.team_stat = team_slash(interaction, 'en', 'increase') if self.button_states[custom_id] else team_slash(interaction, 'en', 'decrease')
                elif custom_id == "same_purpose":
                    self.team_stat = team_slash(interaction, 'en', 'increase') if self.button_states[custom_id] else team_slash(interaction, 'en', 'decrease')
                elif custom_id == "mistrust":
                    self.team_stat = team_slash(interaction, 'en', 'decrease') if self.button_states[custom_id] else team_slash(interaction, 'en', 'increase')
                elif custom_id == "ill_prepared":
                    self.team_stat = team_slash(interaction, 'en', 'decrease') if self.button_states[custom_id] else team_slash(interaction, 'en', 'increase')

                if prev_team != self.team_stat:
                    self.embed.add_field(name=self.team_stat, value=f'\nTeam has been updated to {self.team_stat}.')
                
                self.update_buttons()
                await interaction.response.edit_message(content=self.team_stat, embed=self.embed, view=self)
            return callback

    @bot.tree.command(name="battle", description="Enter Battle")
    async def battle(interaction: discord.Interaction):
        embed, addendum = slash_parse(interaction, 153, 0)
        team_stat = team_slash(interaction, 'en', 'check')
        
        view = BattleView(interaction, team_stat, embed)
        await interaction.response.send_message(content=team_stat, embed=embed, view=view)

    # --- Right-Click Context Menus ---

    # Right-click a Message -> "Spend Team"
    @bot.tree.context_menu(name="Spend Team")
    async def context_spend_team(interaction: discord.Interaction, message: discord.Message):
        from config_interactions import team_slash
        logger.info(f"{interaction.guild}|{interaction.user.display_name}|Context Menu: Spend Team")
        
        # Spend a team pool
        result = team_slash(interaction, 'en', 'decrease')
        
        await interaction.response.send_message(
            content=f"You spent a Team on [this roll]({message.jump_url})! {result}"
        )

    # Right-click a Message -> "My Dashboard"
    @bot.tree.context_menu(name="My Dashboard")
    async def context_my_dashboard(interaction: discord.Interaction, message: discord.Message):
        logger.info(f"{interaction.guild}|{interaction.user.display_name}|Context Menu: My Dashboard")
        await _send_me_dashboard(interaction)

    # Right-click a User -> "View Character"
    @bot.tree.context_menu(name="View Character")
    async def context_view_character(interaction: discord.Interaction, member: discord.Member):
        logger.info(f"{interaction.guild}|{interaction.user.display_name}|Context Menu: View Character for {member.display_name}")
        
        # Fetch their info from storage
        channel_id = getattr(interaction.channel, "id", getattr(interaction, "channel_id", None))
        key = f'{channel_id}/{member.id}'
        char_info = info_from_s3(key, get_s3_client())
        
        if not char_info:
            await interaction.response.send_message(
                f"{member.display_name} doesn't have a character in this channel.", 
                ephemeral=True
            )
            return
            
        embed = discord.Embed(
            title=char_info.get("characterName", "Unknown Character"),
            description=f"A {char_info.get('playbook', 'Unknown').capitalize()} played by {char_info.get('playerName', member.display_name)}",
            color=0x53B0B9
        )
        
        # Add labels
        from playbook_interactions import format_labels
        labels_str = format_labels(char_info.get("labels", {}), 'en')
        embed.add_field(name="Labels", value=labels_str, inline=True)
        
        # Add conditions
        from playbook_interactions import format_conditions
        cond_str = format_conditions(char_info.get("conditions", {}), 'en')
        embed.add_field(name="Conditions", value=cond_str, inline=True)
        
        # Add potential
        embed.add_field(name="Potential", value=f"{char_info.get('potential', 0)}/5", inline=True)

        if member.id == interaction.user.id:
            embed.set_footer(text="Use the buttons below to interact with your character sheet.")
            await interaction.response.send_message(embed=embed, view=MeDashboardView(interaction), ephemeral=True)
        else:
            await interaction.response.send_message(embed=embed, ephemeral=True)

    # Right-click a User -> "View Influence"
    @bot.tree.context_menu(name="View Influence")
    async def context_view_influence(interaction: discord.Interaction, member: discord.Member):
        logger.info(f"{interaction.guild}|{interaction.user.display_name}|Context Menu: View Influence for {member.display_name}")
        
        # If they right clicked themselves, use the existing me/influence UI
        if member.id == interaction.user.id:
            from playbook_interactions import get_influence
            char_info = get_influence(interaction, 'en')
            if char_info in ["I'm sorry but it appears you have no character created", "No other players in the party."]:
                await interaction.response.send_message(char_info, ephemeral=True)
            elif len(char_info['influenceOver']) <= 1:
                await interaction.response.send_message("No other players in the party.", ephemeral=True)
            else:
                view = InfluenceView(interaction, char_info)
                await interaction.response.send_message("Toggle your influence over characters:", view=view, ephemeral=True)
        else:
            await interaction.response.send_message("You can only manage your own influence. Right-click yourself instead!", ephemeral=True)

    # Right-click a User -> "Add Potential"
    @bot.tree.context_menu(name="Add Potential")
    async def context_add_potential(interaction: discord.Interaction, member: discord.Member):
        logger.info(f"{interaction.guild}|{interaction.user.display_name}|Context Menu: Add Potential for {member.display_name}")
        if member.id == interaction.user.id:
            from playbook_interactions import mark_potential_slash
            result = mark_potential_slash(interaction, 'en')
            await interaction.response.send_message(result)
        else:
            await interaction.response.send_message("You can only add potential for your own character. Right-click yourself instead!", ephemeral=True)

    # Right-click a User -> "Remove Potential"
    @bot.tree.context_menu(name="Remove Potential")
    async def context_remove_potential(interaction: discord.Interaction, member: discord.Member):
        logger.info(f"{interaction.guild}|{interaction.user.display_name}|Context Menu: Remove Potential for {member.display_name}")
        if member.id == interaction.user.id:
            from playbook_interactions import remove_potential_slash
            result = remove_potential_slash(interaction, 'en')
            await interaction.response.send_message(result)
        else:
            await interaction.response.send_message("You can only remove potential for your own character. Right-click yourself instead!", ephemeral=True)

    # Right-click a User -> "Lock Label"
    @bot.tree.context_menu(name="Lock Label")
    async def context_lock_label(interaction: discord.Interaction, member: discord.Member):
        if member.id != interaction.user.id:
            await interaction.response.send_message("You can only lock labels for your own character. Right-click yourself instead!", ephemeral=True)
            return

        class LockLabelView(discord.ui.View):
            def __init__(self, original_interaction):
                super().__init__()
                self.original_interaction = original_interaction

            @discord.ui.select(placeholder="Select a label to lock", options=[
                discord.SelectOption(label="Danger", value="danger"),
                discord.SelectOption(label="Freak", value="freak"),
                discord.SelectOption(label="Savior", value="savior"),
                discord.SelectOption(label="Superior", value="superior"),
                discord.SelectOption(label="Mundane", value="mundane"),
                discord.SelectOption(label="Soldier", value="soldier"),
            ])
            async def select_callback(self, select_interaction: discord.Interaction, select: discord.ui.Select):
                if select_interaction.user.id != self.original_interaction.user.id:
                    await select_interaction.response.send_message("This menu is not for you.", ephemeral=True)
                    return
                from playbook_interactions import lock_label_slash
                chosen = select.values[0]
                result = lock_label_slash(select_interaction, 'en', chosen)
                if "already" in result.lower() or "sorry" in result.lower():
                    await select_interaction.response.send_message(result, ephemeral=True)
                    return
                await select_interaction.response.edit_message(content=f"Locked **{chosen.capitalize()}**.", view=None)
                await select_interaction.followup.send(f"**{select_interaction.user.display_name}** locked **{chosen.capitalize()}**.\n{result}")

        await interaction.response.send_message("Which label do you want to lock?", view=LockLabelView(interaction), ephemeral=True)


    # dynamically exec the generated slash commands into this file
    # we don't need to do this here anymore, generated_commands is imported directly in maddie.py
    # with open(os.path.join(os.path.normpath(os.path.join(os.path.realpath(__file__), os.pardir)), "generated_commands.py")) as generated_code:
    #     exec(generated_code.read())