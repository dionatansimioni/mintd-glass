// Diolinux Menu: busca no topo, favoritos em grade, categorias e aplicativos.
// Os textos usam _() com frases que o Cinnamon já traduz.

const AccountsService = imports.gi.AccountsService;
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
const UserWidget = imports.ui.userWidget;
const St = imports.gi.St;
const Tooltips = imports.ui.tooltips;
const Util = imports.misc.util;

// "Usuários" da Administração do sistema; o próprio programa pede a senha.
function openUsers() {
    let found = GLib.find_program_in_path('mintsysadm');
    Util.spawnCommandLine(found ? 'mintsysadm --users' : 'cinnamon-settings user');
}

const LIST_HEIGHT = 300;      // da lista, enquanto o usuário não escolhe um tamanho
const MIN_LIST_HEIGHT = 140;
const MIN_WIDTH = 520;
const PADDING = 18;           // o mesmo de .diolinux-menu-main no tema
const GAP = 12;               // idem, de .diolinux-menu-lists
const SCROLLBAR = 18;
const CORNER = 26;            // área da alça de redimensionar
const FAVORITE_ICON = 48;
const APP_ICON = 32;
const TILE_ICON = 40;
const TILE_WIDTH = 96;          // mínima, no modo grade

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

// Nem toda categoria tem um ícone simbólico com o próprio nome.
function symbolicIcon(gicon) {
    let name = gicon && gicon.get_names ? gicon.get_names()[0] : '';
    let theme = Gtk.IconTheme.get_default();
    let special = { 'preferences-system': 'xsi-applications-administration', 'preferences-desktop': 'xsi-preferences-desktop' };
    return [special[name], `xsi-${name}`, name].find(n => n && theme.has_icon(`${n}-symbolic`)) || 'xsi-applications-other';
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

// O redimensionador do Cinnamon só reage a 10px das bordas; aqui a alça do canto
// também conta, e a borda por onde o menu está preso ao painel ou à lateral não.
class Resizer extends Applet.PopupResizeHandler {
    // corner: função que devolve { right, bottom }, o canto em que está a alça
    // centered: função que diz se o menu cresce para os dois lados
    constructor(corner, centered, ...args) {
        super(...args);
        this._corner = corner;
        this._centered = centered;
    }

    // Centralizado, só metade do crescimento vai para o lado da alça: dobrar o
    // movimento mantém o canto sob o ponteiro.
    _updateDragPosition(event) {
        if (!this._centered()) return super._updateDragPosition(event);
        let [x, y] = event.get_coords(), start = this._drag_start_position;
        return super._updateDragPosition({ get_coords: () => [2 * x - start.x, 2 * y - start.y] });
    }

    _inCorner(x, y) {
        let { right, bottom } = this._corner(), size = CORNER * global.ui_scale;
        let { x: ax, y: ay } = this.actor, [w, h] = this.actor.get_size();
        let dx = right ? ax + w - x : x - ax, dy = bottom ? ay + h - y : y - ay;
        return dx >= 0 && dy >= 0 && dx <= size && dy <= size;
    }

    _in_top_resize_zone(x, y) { return !this._corner().bottom && (super._in_top_resize_zone(x, y) || this._inCorner(x, y)); }
    _in_bottom_resize_zone(x, y) { return this._corner().bottom && (super._in_bottom_resize_zone(x, y) || this._inCorner(x, y)); }
    _in_left_resize_zone(x, y) { return !this._corner().right && (super._in_left_resize_zone(x, y) || this._inCorner(x, y)); }
    _in_right_resize_zone(x, y) { return this._corner().right && (super._in_right_resize_zone(x, y) || this._inCorner(x, y)); }
}

class DiolinuxMenu extends Applet.IconApplet {
    constructor(metadata, orientation, panelHeight, instanceId) {
        super(orientation, panelHeight, instanceId);
        this.setAllowedLayout(Applet.AllowedLayout.BOTH);
        this.set_applet_tooltip(_("Menu"));

        this.settings = new Settings.AppletSettings(this, metadata.uuid, instanceId);
        this.settings.bind('overlay-key', 'overlayKey', () => this._bindKey());
        this.settings.bind('columns', 'columns', () => this._loadFavorites());
        this.settings.bind('menu-icon', 'menuIcon', () => this._updateIcon());
        this.settings.bind('app-view', 'appView', () => this._loadApps());
        this.settings.bind('symbolic-categories', 'symbolicCategories', () => this._loadApps());
        this.settings.bind('centered', 'centered');
        this._updateIcon();
        this.settings.bind('popup-width', 'popupWidth');
        this.settings.bind('popup-height', 'popupHeight');    // 0 = altura natural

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

    // Aceita um nome do tema de ícones ou um arquivo.
    _updateIcon() {
        let icon = this.menuIcon, symbolic = /-symbolic(\.svg)?$/.test(icon);
        if (icon.startsWith('/') && GLib.file_test(icon, GLib.FileTest.EXISTS)) {
            if (symbolic) this.set_applet_icon_symbolic_path(icon);
            else this.set_applet_icon_path(icon);
        } else if (icon && Gtk.IconTheme.get_default().has_icon(icon)) {
            if (symbolic) this.set_applet_icon_symbolic_name(icon);
            else this.set_applet_icon_name(icon);
        } else {
            this.set_applet_icon_symbolic_name('cinnamon-symbolic');
        }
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
        // O tamanho precisa estar certo antes de o Cinnamon calcular a posição.
        let { open } = this.menu;
        // Só depois de mostrado ele tem estilo; escondê-lo em seguida não chega à tela.
        this.menu.open = animate => {
            if (!this.menu.isOpen) {
                this.menu.actor.show();
                this._applySize();
                this.menu.actor.hide();
            }
            open.call(this.menu, animate);
        };
        // Pelo protótipo, na hora: a extensão o substitui depois de o applet carregar.
        this.menu._calculatePosition = () => this.centered ? this._centerPosition()
            : PopupMenu.PopupMenu.prototype._calculatePosition.call(this.menu);

        // Camadas: o conteúdo, a alça e, por cima, o menu de contexto.
        let stack = new St.Widget({ layout_manager: new Clutter.BinLayout() });
        this.menu.addActor(stack);
        let main = this._main = new St.BoxLayout({ vertical: true, style_class: 'diolinux-menu-main' });
        stack.add_child(main);
        this._grip = new St.DrawingArea({ style_class: 'diolinux-menu-grip', reactive: false, x_expand: true, y_expand: true,
                                          width: 14 * global.ui_scale, height: 14 * global.ui_scale });
        this._grip.connect('repaint', () => this._drawGrip());
        stack.add_child(this._grip);
        this._layer = new St.Widget({ layout_manager: new Clutter.FixedLayout(), reactive: true, visible: false,
                                      x_expand: true, y_expand: true });
        this._layer.connect('button-press-event', () => { this._closeContext(); return Clutter.EVENT_STOP; });
        stack.add_child(this._layer);
        this._orientation = orientation;
        this._resizer = new Resizer(() => this._gripCorner(), () => this.centered, this.menu.actor, () => this._orientation,
                                    (w, h) => this._onResized(w, h), () => main.width, () => main.height);

        this._entry = new St.Entry({ name: 'menu-search-entry', hint_text: _("Search"), track_hover: true, can_focus: true });
        this._entry.set_primary_icon(new St.Icon({ icon_name: 'xsi-search', icon_type: St.IconType.SYMBOLIC, style_class: 'diolinux-menu-search-icon' }));
        this._entry.clutter_text.connect('text-changed', () => this._filter());
        this._entry.clutter_text.connect('key-press-event', (a, event) => this._onKey(event));
        main.add(this._entry, { x_fill: true });

        this._favoritesTitle = new St.Label({ text: _("Favorites"), style_class: 'diolinux-menu-title' });
        this._favoritesBox = new St.BoxLayout({ vertical: true, style_class: 'diolinux-menu-favorites' });
        main.add(this._favoritesTitle);
        main.add(this._favoritesBox, { x_fill: true });

        this._body = new St.BoxLayout({ vertical: true, style_class: 'diolinux-menu-body' });
        main.add(this._body, { expand: true });
        // Na grade as categorias ficam recolhidas; este botão as revela e mostra a atual.
        this._showCategories = false;
        this._categoryToggle = makeButton('diolinux-menu-toggle', new St.Icon({ icon_name: 'xsi-open-menu', icon_type: St.IconType.SYMBOLIC, icon_size: 16 }),
            ' ', { onClick: () => this._toggleCategories() });
        this._body.add(this._categoryToggle, { x_fill: false, x_align: St.Align.START });
        let body = new St.BoxLayout({ style_class: 'diolinux-menu-lists' });
        this._body.add(body, { expand: true, x_fill: true, y_fill: true });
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
        let user = AccountsService.UserManager.get_default().get_user(GLib.get_user_name());
        let avatar = new UserWidget.Avatar(user, { iconSize: 32 });
        let refresh = () => { if (user.is_loaded) avatar.update(); };
        let ids = ['notify::is-loaded', 'changed'].map(sig => user.connect(sig, refresh));
        avatar.connect('destroy', () => ids.forEach(id => user.disconnect(id)));
        refresh();
        let userName = GLib.get_real_name() === 'Unknown' ? GLib.get_user_name() : GLib.get_real_name();
        let userBox = new St.BoxLayout({ style_class: 'diolinux-menu-user-box' });
        userBox.add(avatar, { y_fill: false, y_align: St.Align.MIDDLE });
        userBox.add(new St.Label({ text: userName }), { y_fill: false, y_align: St.Align.MIDDLE });
        this._userButton = new St.Button({ style_class: 'diolinux-menu-user', reactive: true, can_focus: true, track_hover: true, child: userBox });
        let usersTitle = GLib.dgettext('mintsysadm', 'Users');
        this._userButton.set_accessible_name(`${userName}, ${usersTitle}`);
        this._userButton.connect('clicked', () => { this.menu.close(); openUsers(); });
        this._userButton.connect('notify::hover', () => { this._hint.text = this._userButton.hover ? usersTitle : ''; });
        footer.add(this._userButton, { y_fill: false, y_align: St.Align.MIDDLE });
        footer.add(new St.Bin(), { expand: true });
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
        footer.insert_child_at_index(this._hint, 2);
    }

    _centerPosition() {
        let monitor = Main.layoutManager.findMonitorForActor(this.actor);
        let area = global.workspace_manager.get_active_workspace().get_work_area_for_monitor(monitor.index);
        let [, , width, height] = this.menu.actor.get_preferred_size();
        return [Math.round(area.x + (area.width - width) / 2), Math.round(area.y + (area.height - height) / 2)];
    }

    // A alça fica no canto oposto ao que prende o menu.
    _gripCorner() {
        let monitor = Main.layoutManager.findMonitorForActor(this.actor), menu = this.menu.actor;
        if (this.centered) return { right: true, bottom: this._orientation === St.Side.TOP };
        return { right: menu.x + menu.width / 2 <= monitor.x + monitor.width / 2,
                 bottom: this._orientation === St.Side.TOP };
    }

    _drawGrip() {
        let cr = this._grip.get_context(), [w, h] = this._grip.get_surface_size();
        let { right, bottom } = this._gripCorner();
        if (!right) { cr.translate(w, 0); cr.scale(-1, 1); }
        if (bottom) { cr.translate(0, h); cr.scale(1, -1); }
        let color = this._grip.get_theme_node().get_foreground_color();
        cr.setSourceRGBA(color.red / 255, color.green / 255, color.blue / 255, color.alpha / 255);
        cr.setLineWidth(1.6 * global.ui_scale);
        cr.setLineCap(1);
        // Dois arcos que acompanham a curva do canto.
        for (let r of [0.45, 0.85]) {
            cr.newSubPath();
            cr.arc(w * 0.08, h * 0.92, w * r, -Math.PI / 2 + 0.25, -0.25);
            cr.stroke();
        }
        cr.$dispose();
    }

    // Tamanho escolhido pelo usuário ou o natural, limitado ao que cabe na tela.
    // Fixar a altura impede o menu de mudar de tamanho durante a busca.
    _applySize(width = this.popupWidth, height = this.popupHeight) {
        let scale = global.ui_scale, monitor = Main.layoutManager.findMonitorForActor(this.actor);
        let area = global.workspace_manager.get_active_workspace().get_work_area_for_monitor(monitor.index);
        width = Math.max(MIN_WIDTH, Math.min(width, area.width / scale - 32));
        this._main.set_width(width * scale);
        let cell = Math.floor((width - 2 * PADDING) / this.columns) * scale;
        this._favoritesBox.get_children().forEach(row => row.get_children().forEach(b => b.set_width(cell)));

        this._body.set_height(LIST_HEIGHT * scale);
        this._main.set_height(-1);
        let natural = this._main.get_preferred_height(width * scale)[1] / scale;
        this._body.set_height(-1);
        height = Math.max(natural - LIST_HEIGHT + MIN_LIST_HEIGHT, Math.min(height || natural, area.height / scale - 32));
        this._main.set_height(height * scale);
        this._layoutTiles();

        let { right, bottom } = this._gripCorner();
        this._grip.x_align = right ? Clutter.ActorAlign.END : Clutter.ActorAlign.START;
        this._grip.y_align = bottom ? Clutter.ActorAlign.END : Clutter.ActorAlign.START;
        this._grip.queue_repaint();
        return [width, height];
    }

    _onResized(width, height) {
        this._closeContext();
        let size = this._applySize(width / global.ui_scale, height / global.ui_scale);
        if (!this._resizer.resizingInProgress) [this.popupWidth, this.popupHeight] = size.map(Math.round);
    }

    _launch(app) {
        this.menu.close();
        app.open_new_window(-1);
    }

    // Mesmas opções do menu original, em um cartão sobre o menu. Não muda o
    // tamanho de nada: o conteúdo não salta e o blur atrás dele não é refeito.
    _openContext(app, source) {
        let again = this._context && this._context.source === source;
        this._closeContext();
        if (again) return;

        let menu = new PopupMenu.PopupMenuSection();
        menu.actor.set_style_class_name('diolinux-menu-context');
        menu.actor.reactive = true;
        menu.actor.connect('button-press-event', () => Clutter.EVENT_STOP);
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

        this._context = { menu, source };
        this._layer.add_child(menu.actor);
        this._layer.show();
        this._placeContext(menu.actor);
    }

    // Junto ao ponteiro, e sempre inteiro dentro do menu.
    _placeContext(actor) {
        let [ok, px, py] = this._layer.transform_stage_point(...global.get_pointer().slice(0, 2));
        let [, , width, height] = actor.get_preferred_size();
        let [w, h] = this._main.get_size(), gap = 8 * global.ui_scale;
        let clamp = (v, size, total) => Math.round(Math.max(gap, Math.min(v, total - size - gap)));
        actor.set_position(clamp(ok ? px : 0, width, w), clamp(ok ? py : 0, height, h));
    }

    _closeContext() {
        if (!this._context) return;
        let { menu } = this._context;
        this._context = null;
        this._layer.hide();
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
        let row = null;
        apps.forEach((app, i) => {
            if (i % this.columns === 0) {
                row = new St.BoxLayout();
                this._favoritesBox.add(row);
            }
            let button = makeButton('diolinux-menu-favorite', app.create_icon_texture(FAVORITE_ICON), app.get_name(), {
                vertical: true, onClick: () => this._launch(app), onSecondary: source => this._openContext(app, source) });
            new Tooltips.Tooltip(button, app.get_name());    // o nome pode estar cortado
            row.add(button);
        });
        this._hasFavorites = apps.length > 0;
        this._updateVisibility();
        if (this.menu.isOpen) this._applySize();
    }

    _loadApps() {
        this._closeContext();
        this._appsBox.destroy_all_children();
        this._categoriesBox.destroy_all_children();
        this._selected = null;
        let [apps, categories] = loadApps();

        let grid = this.appView === 'grid';
        // Largura mínima zero: quem manda é o menu, não a grade.
        this._tiles = grid ? new St.Widget({ layout_manager: new Clutter.FixedLayout(), min_width: 0, natural_width: 0 }) : null;
        if (grid) this._appsBox.add(this._tiles, { x_fill: true });
        this._rows = apps.map(({ app, categories: cats }) => {
            let button = makeButton(grid ? 'diolinux-menu-tile' : 'diolinux-menu-app', app.create_icon_texture(grid ? TILE_ICON : APP_ICON), app.get_name(), {
                vertical: grid, description: grid ? null : app.get_description(),
                onClick: () => this._launch(app), onSecondary: source => this._openContext(app, source) });
            if (grid) {
                new Tooltips.Tooltip(button, app.get_name());
                this._tiles.add_child(button);
            } else {
                this._appsBox.add(button, { x_fill: true });
            }
            let row = { app, button, cats, name: normalize(app.get_name()),
                        text: normalize([app.get_name(), app.get_description(), app.get_keywords(), app.get_id()].join(' ')) };
            button.connect('notify::hover', () => { if (button.hover && this._pointerMoved()) this._select(row, false); });
            return row;
        });

        this._categoryButtons = [{ id: null, name: _("All Applications"), icon: null }, ...categories].map(({ id, name, icon }) => {
            let image = icon && this.symbolicCategories ? new St.Icon({ icon_name: symbolicIcon(icon), icon_type: St.IconType.SYMBOLIC, icon_size: 18 })
                             : icon ? new St.Icon({ gicon: icon, icon_size: 18 })
                             : new St.Icon({ icon_name: 'xsi-view-app-grid', icon_type: St.IconType.SYMBOLIC, icon_size: 18 });
            let button = makeButton('diolinux-menu-category', image, name, { onClick: () => { this._category = id; this._filter(); } });
            let mark = new St.Widget({ style_class: 'diolinux-menu-category-mark' });
            button.get_child().insert_child_at_index(mark, 0);
            button.get_child().child_set(mark, { y_fill: false, y_align: St.Align.MIDDLE });
            this._categoriesBox.add(button, { x_fill: true });
            return { id, name, button };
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
        this._layoutTiles();
    }

    // Distribui os aplicativos visíveis em colunas iguais.
    _layoutTiles() {
        let rows = this._visibleRows(), scale = global.ui_scale;
        // Só aberto o menu tem estilo para medir; _applySize passa por aqui de novo.
        if (!this._tiles || !this.menu.actor.visible) return;
        // Calculada, e não lida da lista, que ainda pode ter a largura anterior.
        let side = this._categoriesView.visible ? this._categoriesView.get_preferred_width(-1)[1] + GAP * scale : 0;
        let width = this._main.width - (2 * PADDING + SCROLLBAR) * scale - side;
        let columns = this._tileColumns = Math.max(1, Math.floor(width / (TILE_WIDTH * scale)));
        let cell = Math.floor(width / columns);
        rows.forEach(({ button }) => button.set_size(-1, -1));    // para medir de novo
        let height = Math.max(0, ...rows.map(r => r.button.get_preferred_height(-1)[1]));
        rows.forEach(({ button }, i) => {
            button.set_size(cell, height);
            button.set_position(i % columns * cell, Math.floor(i / columns) * height);
        });
        this._tiles.set_height(Math.ceil(rows.length / columns) * height);
    }

    _visibleRows() { return this._rows.filter(r => r.button.visible); }

    _updateVisibility() {
        let searching = this._query.length > 0;
        this._favoritesTitle.visible = this._favoritesBox.visible = this._hasFavorites && !searching;
        let grid = this.appView === 'grid';
        this._categoryToggle.visible = grid && !searching;
        this._categoriesView.visible = !searching && (!grid || this._showCategories);
        this._categoryToggle.change_style_pseudo_class('checked', this._showCategories);
        let current = (this._categoryButtons || []).find(c => c.id === this._category);
        if (!current) return;
        this._categoryToggle.get_child().get_child_at_index(1).get_first_child().text = current.name;
        this._categoryToggle.set_accessible_name(`${_("Categories")}: ${current.name}`);
    }

    _toggleCategories() {
        this._closeContext();
        this._showCategories = !this._showCategories;
        this._updateVisibility();
        this._layoutTiles();
        if (!this._showCategories || !Main.wm.desktop_effects_menus) return;
        this._categoriesView.opacity = 0;
        this._categoriesView.ease({ opacity: 255, duration: 150, mode: Clutter.AnimationMode.EASE_OUT_QUAD });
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
        if (key === Clutter.KEY_Escape && this._context) {
            this._closeContext();
            return Clutter.EVENT_STOP;
        }
        if (key === Clutter.KEY_Escape && this._query) {
            this._entry.set_text('');
            return Clutter.EVENT_STOP;
        }
        let line = this._tiles ? this._tileColumns : 1;
        let step = key === Clutter.KEY_Down ? line : key === Clutter.KEY_Up ? -line : 0;
        // Na grade, as setas laterais andam entre os itens depois de escolhido um.
        if (this._tiles && this._selected && !this._query)
            step = step || (key === Clutter.KEY_Right ? 1 : key === Clutter.KEY_Left ? -1 : 0);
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
            this._showCategories = false;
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
