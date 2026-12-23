// Diolinux Menu: busca no topo, favoritos em grade, categorias e aplicativos.
// Os textos usam _() com frases que o Cinnamon já traduz.

const Applet = imports.ui.applet;
const AppFavorites = imports.ui.appFavorites;
const CMenu = imports.gi.CMenu;
const Cinnamon = imports.gi.Cinnamon;
const Clutter = imports.gi.Clutter;
const Gio = imports.gi.Gio;
const GLib = imports.gi.GLib;
const Gtk = imports.gi.Gtk;
const GnomeSession = imports.misc.gnomeSession;
const FileUtils = imports.misc.fileUtils;
const Main = imports.ui.main;
const Mainloop = imports.mainloop;
const PopupMenu = imports.ui.popupMenu;
const Settings = imports.ui.settings;
const St = imports.gi.St;
const Util = imports.misc.util;

const WIDTH = 680;
const LIST_HEIGHT = 300;
const FAVORITE_ICON = 48;
const APP_ICON = 32;

const appSystem = Cinnamon.AppSystem.get_default();
const normalize = s => (s || '').normalize('NFKD').replace(/\p{Grapheme_Extend}/gu, '').toLowerCase();
const byName = (a, b) => a.localeCompare(b, undefined, { sensitivity: 'base', ignorePunctuation: true });

// Percorre o menu do sistema: [{ app, categories: Set }] e [{ id, name, icon }].
function loadApps() {
    let apps = new Map(), categories = [];
    let walk = (dir, topId) => {
        let iter = dir.iter(), type, found = false;
        while ((type = iter.next()) !== CMenu.TreeItemType.INVALID) {
            if (type === CMenu.TreeItemType.ENTRY) {
                let app = appSystem.lookup_app(iter.get_entry().get_desktop_file_id());
                if (!app || app.get_nodisplay()) continue;
                if (!apps.has(app)) apps.set(app, new Set());
                apps.get(app).add(topId);
                found = true;
            } else if (type === CMenu.TreeItemType.DIRECTORY) {
                found = walk(iter.get_directory(), topId) || found;
            }
        }
        return found;
    };
    let iter = appSystem.get_tree().get_root_directory().iter(), type;
    while ((type = iter.next()) !== CMenu.TreeItemType.INVALID) {
        if (type !== CMenu.TreeItemType.DIRECTORY) continue;
        let dir = iter.get_directory();
        if (!dir.get_is_nodisplay() && walk(dir, dir.get_menu_id()))
            categories.push({ id: dir.get_menu_id(), name: dir.get_name(), icon: dir.get_icon() });
    }
    categories.sort((a, b) => byName(a.name, b.name));
    let list = [...apps].map(([app, cats]) => ({ app, categories: cats }))
        .sort((a, b) => byName(a.app.get_name(), b.app.get_name()));
    return [list, categories];
}

// Botão com ícone e texto; clique direito chama onSecondary.
function makeButton(styleClass, icon, text, { vertical = false, onClick, onSecondary = null, description = null }) {
    let button = new St.Button({ style_class: styleClass, reactive: true, can_focus: true, track_hover: true,
                                 x_fill: true, y_fill: true,
                                 button_mask: St.ButtonMask.ONE | (onSecondary ? St.ButtonMask.THREE : 0) });
    let box = new St.BoxLayout({ vertical, style_class: `${styleClass}-box` });
    if (icon) box.add(icon, vertical ? { x_fill: false, x_align: St.Align.MIDDLE } : { y_fill: false, y_align: St.Align.MIDDLE });
    let labels = new St.BoxLayout({ vertical: true });
    let addLabel = (t, cls) => {
        let label = new St.Label({ text: t, style_class: cls });
        labels.add(label, { x_fill: !vertical, x_align: vertical ? St.Align.MIDDLE : St.Align.START });
    };
    if (text) addLabel(text, `${styleClass}-label`);
    if (description) addLabel(description, 'diolinux-menu-description');
    if (text) box.add(labels, { expand: true, x_fill: true, y_fill: false, y_align: St.Align.MIDDLE });
    button.set_child(box);
    button.set_accessible_name(text || '');
    button.connect('clicked', (b, which) => which === 3 && onSecondary ? onSecondary(button) : onClick());
    return button;
}

class DiolinuxMenu extends Applet.IconApplet {
    constructor(metadata, orientation, panelHeight, instanceId) {
        super(orientation, panelHeight, instanceId);
        this.setAllowedLayout(Applet.AllowedLayout.BOTH);
        let logo = 'linuxmint-logo-ring-symbolic';    // fora do Mint, usa o do Cinnamon
        this.set_applet_icon_symbolic_name(Gtk.IconTheme.get_default().has_icon(logo) ? logo : 'cinnamon-symbolic');
        this.set_applet_tooltip(_("Menu"));

        this.settings = new Settings.AppletSettings(this, metadata.uuid, instanceId);
        this.settings.bind('overlay-key', 'overlayKey', () => this._bindKey());
        this.settings.bind('columns', 'columns', () => this._loadFavorites());

        this._session = new GnomeSession.SessionManager();
        this._context = null;
        this._category = null;
        this._rows = [];
        this._selected = null;

        this.menuManager = new PopupMenu.PopupMenuManager(this);
        this._buildMenu(orientation);
        this._loadApps();
        this._loadFavorites();
        this._bindKey();

        this._appsId = appSystem.connect('installed-changed', () => { this._loadApps(); this._loadFavorites(); });
        this._favorites = AppFavorites.getAppFavorites();
        this._favoritesId = this._favorites.connect('changed', () => this._loadFavorites());
    }

    _bindKey() {
        Main.keybindingManager.addXletHotKey(this, 'overlay-key', this.overlayKey, () => {
            if (!Main.overview.visible && !Main.expo.visible) this.menu.toggle();
        });
    }

    _buildMenu(orientation) {
        this.menu = new Applet.AppletPopupMenu(this, orientation);
        this.menu.setCustomStyleClass('diolinux-menu');
        this.menuManager.addMenu(this.menu);
        this.menu.connect('open-state-changed', (menu, open) => this._onToggled(open));

        let main = new St.BoxLayout({ vertical: true, style_class: 'diolinux-menu-main' });
        main.set_width(WIDTH * global.ui_scale);
        this.menu.addActor(main);

        this._entry = new St.Entry({ name: 'menu-search-entry', hint_text: _("Search"), track_hover: true, can_focus: true });
        this._entry.set_primary_icon(new St.Icon({ icon_name: 'xsi-search', icon_type: St.IconType.SYMBOLIC, style_class: 'diolinux-menu-search-icon' }));
        this._entry.clutter_text.connect('text-changed', () => this._filter());
        this._entry.clutter_text.connect('key-press-event', (a, event) => this._onKey(event));
        main.add(this._entry, { x_fill: true });

        this._favoritesTitle = new St.Label({ text: _("Favorites"), style_class: 'diolinux-menu-title' });
        this._favoritesBox = new St.BoxLayout({ vertical: true, style_class: 'diolinux-menu-favorites' });
        main.add(this._favoritesTitle);
        main.add(this._favoritesBox, { x_fill: true });

        let body = new St.BoxLayout({ style_class: 'diolinux-menu-body' });
        body.set_height(LIST_HEIGHT * global.ui_scale);
        main.add(body, { expand: true });
        let scroller = child => {
            let view = new St.ScrollView({ x_fill: true, y_fill: true, style_class: 'vfade' });
            view.set_policy(St.PolicyType.NEVER, St.PolicyType.AUTOMATIC);
            view.set_auto_scrolling(true);
            view.add_actor(child);
            return view;
        };
        this._categoriesBox = new St.BoxLayout({ vertical: true, style_class: 'diolinux-menu-categories' });
        this._categoriesView = scroller(this._categoriesBox);
        body.add(this._categoriesView, { y_fill: true });
        this._appsBox = new St.BoxLayout({ vertical: true, style_class: 'diolinux-menu-apps' });
        this._appsView = scroller(this._appsBox);
        body.add(this._appsView, { expand: true, x_fill: true, y_fill: true });

        let footer = new St.BoxLayout({ style_class: 'diolinux-menu-footer' });
        main.add(footer, { x_fill: true });
        footer.add(new St.Label({ text: GLib.get_real_name() === 'Unknown' ? GLib.get_user_name() : GLib.get_real_name(), style_class: 'diolinux-menu-user' }),
                   { expand: true, y_fill: false, y_align: St.Align.MIDDLE });
        for (let [icon, name, action, extra] of [
            ['xsi-applications-system-symbolic', _("System Settings"), () => Util.spawnCommandLine('cinnamon-settings'), ''],
            ['xsi-lock-screen', _("Lock Screen"), () => Main.screensaverController.lockScreen(true), ''],
            ['xsi-log-out', _("Log Out"), () => this._session.LogoutRemote(0), ''],
            ['xsi-shutdown', _("Shut Down"), () => this._session.ShutdownRemote(), ' diolinux-menu-power'],
        ]) {
            let button = new St.Button({ style_class: 'diolinux-menu-action' + extra, reactive: true, can_focus: true, track_hover: true,
                                         child: new St.Icon({ icon_name: icon, icon_type: St.IconType.SYMBOLIC, icon_size: 16 }) });
            button.set_accessible_name(name);
            button.connect('clicked', () => { this.menu.close(); action(); });
            button.connect('notify::hover', () => { this._hint.text = button.hover ? name : ''; });
            footer.add(button, { y_fill: false, y_align: St.Align.MIDDLE });
        }
        this._hint = new St.Label({ text: '', style_class: 'diolinux-menu-hint' });
        footer.insert_child_at_index(this._hint, 1);
    }

    _launch(app) {
        this.menu.close();
        app.open_new_window(-1);
    }

    // Mesmas opções do menu original, abertas logo abaixo do item clicado.
    _openContext(app, source) {
        let again = this._context && this._context.source === source;
        this._closeContext();
        if (again) return;

        let menu = new PopupMenu.PopupSubMenu(source);
        let add = (icon, label, action, keepOpen = false) => {
            let item = new PopupMenu.PopupIconMenuItem(label, icon, St.IconType.SYMBOLIC, { focusOnHover: false });
            item.connect('activate', () => {
                this._closeContext();
                if (!keepOpen) this.menu.close();
                action();
                return true;
            });
            menu.addMenuItem(item);
        };
        let info = app.get_app_info(), id = app.get_id(), path = info.get_filename();

        for (let action of info.list_actions())
            add(Util.getDesktopActionIcon(action) || 'xsi-go-next', info.get_action_name(action),
                () => info.launch_action(action, global.create_app_launch_context()));
        if (Main.gpu_offload_supported)
            add('xsi-cpu', _("Run with dedicated GPU"), () => app.launch_offloaded(0, [], -1));
        if (this._favorites.isFavorite(id))
            add('xsi-starred', _("Remove from favorites"), () => this._favorites.removeFavorite(id), true);
        else
            add('xsi-non-starred', _("Add to favorites"), () => this._favorites.addFavorite(id), true);
        add('xsi-list-add', _("Add to panel"), () => this._addToPanel(id));
        if (path) {
            add('xsi-computer', _("Add to desktop"), () => this._addToDesktop(path));
            add('xsi-document-properties', _("Properties"),
                () => Util.spawn(['cinnamon-desktop-editor', '-mlauncher', '-o' + path]));
            if (GLib.file_test('/usr/bin/cinnamon-remove-application', GLib.FileTest.EXISTS))
                add('xsi-edit-delete', _("Uninstall"), () => Util.spawn(['/usr/bin/cinnamon-remove-application', path]));
        }

        // Nos favoritos, o menu entra abaixo da linha; na lista, abaixo do app.
        let anchor = source.get_parent() === this._appsBox ? source : source.get_parent();
        anchor.get_parent().insert_child_above(menu.actor, anchor);
        this._context = { menu, source };
        menu.open(false);
    }

    _closeContext() {
        if (!this._context) return;
        let { menu } = this._context;
        this._context = null;
        menu.close(false);
        // O item ainda está tratando o clique; destruir só depois.
        Mainloop.idle_add(() => { menu.destroy(); return false; });
    }

    _addToPanel(id) {
        let { Roles } = Main.AppletManager;
        if (!Main.AppletManager.get_role_provider_exists(Roles.PANEL_LAUNCHER)) {
            let next = global.settings.get_int('next-applet-id');
            global.settings.set_int('next-applet-id', next + 1);
            global.settings.set_strv('enabled-applets',
                [...global.settings.get_strv('enabled-applets'), `panel1:center:0:panel-launchers@cinnamon.org:${next}`]);
        }
        let tries = 10;    // o applet recém-adicionado leva um instante para carregar
        Mainloop.timeout_add(100, () => {
            let launcher = Main.AppletManager.get_role_provider(Roles.PANEL_LAUNCHER);
            if (launcher) launcher.acceptNewLauncher(id);
            return !launcher && --tries > 0;
        });
    }

    _addToDesktop(path) {
        let file = Gio.file_new_for_path(path);
        let desktop = FileUtils.getUserDesktopDir();
        if (!desktop) return;
        let target = Gio.file_new_for_path(`${desktop}/${file.get_basename()}`);
        try {
            file.copy(target, Gio.FileCopyFlags.NONE, null, null);
            FileUtils.changeModeGFile(target, 755);
        } catch (e) {
            global.logError(e);
        }
    }

    _loadFavorites() {
        this._closeContext();
        this._favoritesBox.destroy_all_children();
        let apps = AppFavorites.getAppFavorites().getFavorites();
        let row = null, cell = Math.floor((WIDTH - 36) / this.columns) * global.ui_scale;
        apps.forEach((app, i) => {
            if (i % this.columns === 0) {
                row = new St.BoxLayout();
                this._favoritesBox.add(row);
            }
            let button = makeButton('diolinux-menu-favorite', app.create_icon_texture(FAVORITE_ICON), app.get_name(), {
                vertical: true, onClick: () => this._launch(app), onSecondary: source => this._openContext(app, source) });
            button.set_width(cell);
            row.add(button);
        });
        this._hasFavorites = apps.length > 0;
        this._updateVisibility();
    }

    _loadApps() {
        this._closeContext();
        this._appsBox.destroy_all_children();
        this._categoriesBox.destroy_all_children();
        this._selected = null;
        let [apps, categories] = loadApps();

        this._rows = apps.map(({ app, categories: cats }) => {
            let button = makeButton('diolinux-menu-app', app.create_icon_texture(APP_ICON), app.get_name(), {
                description: app.get_description(), onClick: () => this._launch(app), onSecondary: source => this._openContext(app, source) });
            this._appsBox.add(button, { x_fill: true });
            let row = { app, button, cats, name: normalize(app.get_name()),
                        text: normalize([app.get_name(), app.get_description(), app.get_keywords(), app.get_id()].join(' ')) };
            button.connect('notify::hover', () => { if (button.hover && this._pointerMoved()) this._select(row, false); });
            return row;
        });

        this._categoryButtons = [{ id: null, name: _("All Applications"), icon: null }, ...categories].map(({ id, name, icon }) => {
            let image = icon ? new St.Icon({ gicon: icon, icon_size: 18 })
                             : new St.Icon({ icon_name: 'xsi-view-app-grid', icon_type: St.IconType.SYMBOLIC, icon_size: 18 });
            let button = makeButton('diolinux-menu-category', image, name, { onClick: () => { this._category = id; this._filter(); } });
            this._categoriesBox.add(button, { x_fill: true });
            return { id, button };
        });
        this._filter();
    }

    get _query() { return normalize(this._entry.get_text().trim()); }

    // A lista muda sob o ponteiro parado enquanto se digita; isso não é escolha
    // do usuário e não pode trocar o que o Enter vai abrir.
    _pointerMoved() {
        let [x, y] = global.get_pointer();
        return !this._pointer || x !== this._pointer[0] || y !== this._pointer[1];
    }

    // Mostra os apps da categoria ou, havendo busca, os que casam com ela.
    _filter() {
        this._closeContext();
        this._pointer = global.get_pointer();
        let words = this._query.split(/\s+/).filter(w => w);
        for (let row of this._rows)
            row.button.visible = words.length ? words.every(w => row.text.includes(w))
                                              : !this._category || row.cats.has(this._category);
        for (let { id, button } of this._categoryButtons || [])
            button.change_style_pseudo_class('checked', id === this._category);
        this._appsView.get_vscroll_bar().get_adjustment().set_value(0);

        // Na busca, quem tem o termo no começo do nome é a melhor escolha.
        let visible = this._visibleRows();
        let best = words.length ? visible.find(r => r.name.startsWith(words[0])) || visible.find(r => r.name.includes(words[0])) || visible[0] : null;
        this._select(best || null);
        this._updateVisibility();
    }

    _visibleRows() { return this._rows.filter(r => r.button.visible); }

    _updateVisibility() {
        let searching = this._query.length > 0;
        this._favoritesTitle.visible = this._favoritesBox.visible = this._hasFavorites && !searching;
        this._categoriesView.visible = !searching;
    }

    _select(row, scroll = true) {
        if (this._selected) this._selected.button.remove_style_pseudo_class('selected');
        this._selected = row;
        if (!row) return;
        row.button.add_style_pseudo_class('selected');
        if (!scroll) return;
        let adj = this._appsView.get_vscroll_bar().get_adjustment();
        let box = row.button.get_allocation_box();
        if (box.y1 < adj.value) adj.set_value(box.y1);
        else if (box.y2 > adj.value + adj.page_size) adj.set_value(box.y2 - adj.page_size);
    }

    _onKey(event) {
        let key = event.get_key_symbol();
        if (key === Clutter.KEY_Return || key === Clutter.KEY_KP_Enter) {
            if (this._selected) this._launch(this._selected.app);
            return Clutter.EVENT_STOP;
        }
        if (key === Clutter.KEY_Escape && this._query) {
            this._entry.set_text('');
            return Clutter.EVENT_STOP;
        }
        let step = key === Clutter.KEY_Down ? 1 : key === Clutter.KEY_Up ? -1 : 0;
        if (!step) return Clutter.EVENT_PROPAGATE;
        let rows = this._visibleRows();
        if (rows.length) {
            let i = rows.indexOf(this._selected);
            this._select(rows[Math.max(0, Math.min(rows.length - 1, i < 0 ? 0 : i + step))]);
        }
        return Clutter.EVENT_STOP;
    }

    _onToggled(open) {
        this.actor.change_style_pseudo_class('active', open);
        if (open) {
            global.stage.set_key_focus(this._entry);
        } else {
            this._category = null;
            this._entry.set_text('');
            this._filter();
        }
    }

    on_applet_clicked() { this.menu.toggle(); }

    on_orientation_changed(orientation) {
        this.menu.destroy();
        this._buildMenu(orientation);
        this._loadApps();
        this._loadFavorites();
    }

    on_applet_removed_from_panel() {
        Main.keybindingManager.removeXletHotKey(this, 'overlay-key');
        appSystem.disconnect(this._appsId);
        this._favorites.disconnect(this._favoritesId);
        this.settings.finalize();
        this.menu.destroy();
    }
}

function main(metadata, orientation, panelHeight, instanceId) {
    return new DiolinuxMenu(metadata, orientation, panelHeight, instanceId);
}
