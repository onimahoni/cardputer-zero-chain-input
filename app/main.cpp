#include "lvgl.h"

#include <algorithm>
#include <array>
#include <chrono>
#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <future>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>
#include <fcntl.h>
#include <linux/input.h>
#include <unistd.h>

namespace {
constexpr const char *backend = "/usr/share/APPLaunch/lib/chain-input/manage-launch";
constexpr const char *keyboard = "/dev/input/by-path/platform-3f804000.i2c-event";
constexpr unsigned background = 0x111921;
constexpr unsigned accent = 0x80e6c6;
constexpr unsigned ink = 0xf0f6f7;
constexpr unsigned muted = 0xacc0c6;
constexpr int row_count = 5;
volatile std::sig_atomic_t running = 1;

enum class Action { Status, Activate, Scan, Apply };
struct Result {
    bool ok;
    std::string text;
};

uint32_t tick()
{
    using namespace std::chrono;
    return duration_cast<milliseconds>(steady_clock::now().time_since_epoch()).count();
}

Result request(Action action, int enter, int escape)
{
    const std::string commands[] = {"status", "activate", "scan", "apply"};
    std::string command = std::string(backend) + " " + commands[static_cast<int>(action)];
    if (action == Action::Apply) {
        command += " " + std::to_string(enter) + " " + std::to_string(escape);
    }
    FILE *pipe = popen((command + " 2>&1").c_str(), "r");
    if (!pipe) {
        return {false, "Chain Input konnte nicht gestartet werden."};
    }
    std::string output;
    char buffer[256];
    while (fgets(buffer, sizeof(buffer), pipe)) {
        output += buffer;
    }
    const bool success = pclose(pipe) == 0;
    if (!success) {
        std::cerr << output;
    }
    return {success, output};
}

lv_obj_t *label(lv_obj_t *parent, int x, int y, int width, unsigned color,
                const lv_font_t *font)
{
    auto *object = lv_label_create(parent);
    lv_obj_set_pos(object, x, y);
    lv_obj_set_width(object, width);
    lv_label_set_long_mode(object, LV_LABEL_LONG_CLIP);
    lv_obj_set_style_text_color(object, lv_color_hex(color), 0);
    lv_obj_set_style_text_font(object, font, 0);
    return object;
}

class Panel {
public:
    Panel()
    {
        auto *screen = lv_screen_active();
        lv_obj_set_style_bg_color(screen, lv_color_hex(background), 0);
        lv_obj_remove_flag(screen, LV_OBJ_FLAG_SCROLLABLE);
        lv_label_set_text(label(screen, 10, 5, 120, ink, &lv_font_montserrat_14),
                          "Chain Input");
        status = label(screen, 132, 7, 180, muted, &lv_font_montserrat_10);
        lv_obj_set_style_text_align(status, LV_TEXT_ALIGN_RIGHT, 0);
        for (int i = 0; i < row_count; ++i) {
            rows[i] = lv_obj_create(screen);
            lv_obj_remove_style_all(rows[i]);
            lv_obj_remove_flag(rows[i], LV_OBJ_FLAG_SCROLLABLE);
            lv_obj_set_pos(rows[i], 8, 24 + i * 22);
            lv_obj_set_size(rows[i], 304, 21);
            lv_obj_set_style_bg_opa(rows[i], LV_OPA_COVER, 0);
            lv_obj_set_style_radius(rows[i], 4, 0);
            captions[i] = label(rows[i], 9, 3, 215, ink, &lv_font_montserrat_12);
            values[i] = label(rows[i], 208, 3, 87, accent, &lv_font_montserrat_12);
            lv_label_set_text(values[i], "");
            lv_obj_set_style_text_align(values[i], LV_TEXT_ALIGN_RIGHT, 0);
        }
        message = label(screen, 9, 137, 303, muted, &lv_font_montserrat_10);
        lv_label_set_long_mode(message, LV_LABEL_LONG_WRAP);
        lv_label_set_text(label(screen, 9, 158, 304, muted, &lv_font_montserrat_10),
                          "Pfeile: Auswahl / ID    Enter: Aktion    Esc: Zurueck");
        render();
    }

    void start(Action next)
    {
        action = next;
        busy = true;
        notice = "Bitte warten ...";
        const int enter = enter_id;
        const int escape = escape_id;
        job = std::async(std::launch::async, [next, enter, escape]() {
            return request(next, enter, escape);
        });
        render();
    }

    void poll()
    {
        if (busy && job.wait_for(std::chrono::milliseconds(0)) == std::future_status::ready) {
            busy = false;
            finish(action, job.get());
        }
    }

    void finish(Action completed, const Result &result)
    {
        std::istringstream lines(result.text);
        if (!result.ok) {
            std::getline(lines, notice);
            render();
            return;
        }
        if (completed == Action::Scan) {
            std::string line;
            std::getline(lines, line);
            std::istringstream devices(line);
            int id, type, joysticks = 0;
            keys.clear();
            while (devices >> id >> type) {
                if (type == 3) keys.push_back(id);
                if (type == 4) ++joysticks;
            }
            lines >> enter_id >> escape_id;
            std::getline(lines, line);
            if (keys.size() >= 2 && joysticks == 1) {
                if (!contains(enter_id)) enter_id = keys.front();
                if (!contains(escape_id) || escape_id == enter_id) {
                    escape_id = *std::find_if(keys.begin(), keys.end(), [&](int key) {
                        return key != enter_id;
                    });
                }
                ready = true;
                notice = std::to_string(keys.size()) + " Chain Keys, 1 Joystick erkannt.";
                selected = 2;
            } else {
                ready = false;
                notice = "Benoetigt: 2 Chain Keys und genau 1 Joystick.";
            }
        } else if (completed == Action::Apply) {
            notice = "Belegung gespeichert. Der Dienst laeuft.";
        } else if (completed == Action::Activate) {
            notice = "Grove UART und 5 V sind eingeschaltet.";
        } else {
            notice = "Grove einschalten und Chain-Module suchen.";
        }
        std::getline(lines, board);
        render();
    }

    void press(unsigned code)
    {
        if (busy) return;
        switch (code) {
        case KEY_UP: case KEY_F:
            selected = (selected + row_count - 1) % row_count;
            break;
        case KEY_DOWN: case KEY_X: case KEY_TAB:
            selected = (selected + 1) % row_count;
            break;
        case KEY_LEFT: case KEY_Z:
            change(-1);
            break;
        case KEY_RIGHT: case KEY_C:
            change(1);
            break;
        case KEY_ESC:
            running = 0;
            break;
        case KEY_ENTER: case KEY_KPENTER:
            if (selected == 0) return start(Action::Activate);
            if (selected == 1) return start(Action::Scan);
            if (selected == 4 && ready) return start(Action::Apply);
            if (selected == 4) notice = "Zuerst die Chain-Module suchen.";
            if (selected == 2 || selected == 3) change(1);
            break;
        default:
            return;
        }
        render();
    }

    void self_test()
    {
        finish(Action::Scan, {true, "1 3 2 3 3 4\n1 2\nUART an | Dienst aus\n"});
        if (!ready || selected != 2 || enter_id != 1 || escape_id != 2) {
            throw std::runtime_error("Scan and initial assignment failed");
        }
        press(KEY_RIGHT);
        if (enter_id != 2 || escape_id != 1) {
            throw std::runtime_error("Reordering did not swap the occupied ID");
        }
        finish(Action::Scan, {true, "1 3 2 4\n1 2\nUART an | Dienst aus\n"});
        if (ready) throw std::runtime_error("Incomplete chain accepted");
        std::cout << "PASS: scan, role assignment, swapping and incomplete chain\n";
    }

private:
    std::array<lv_obj_t *, row_count> rows{}, captions{}, values{};
    lv_obj_t *status{}, *message{};
    std::vector<int> keys;
    int selected = 0, enter_id = 1, escape_id = 2;
    bool ready = false, busy = false;
    Action action = Action::Status;
    std::future<Result> job;
    std::string notice, board;

    bool contains(int id) const
    {
        return std::find(keys.begin(), keys.end(), id) != keys.end();
    }

    void change(int step)
    {
        if (!ready || (selected != 2 && selected != 3)) return;
        int &id = selected == 2 ? enter_id : escape_id;
        int &other = selected == 2 ? escape_id : enter_id;
        const auto count = static_cast<int>(keys.size());
        const auto index = static_cast<int>(std::find(keys.begin(), keys.end(), id) - keys.begin());
        const int next = keys[(index + step + count) % count];
        if (next == other) other = id;
        id = next;
    }

    void render() const
    {
        const char *titles[] = {"Grove-Port einschalten", "Chain-Module suchen",
                                "Enter-Taste", "Esc-Taste", "Speichern und installieren"};
        for (int i = 0; i < row_count; ++i) {
            const bool focus = i == selected;
            lv_obj_set_style_bg_color(rows[i], lv_color_hex(focus ? 0x21514a : 0x23303a), 0);
            lv_obj_set_style_text_color(captions[i], lv_color_hex(focus ? accent : ink), 0);
            lv_label_set_text(captions[i], titles[i]);
        }
        lv_label_set_text(values[2], ready ? ("ID " + std::to_string(enter_id)).c_str() : "-");
        lv_label_set_text(values[3], ready ? ("ID " + std::to_string(escape_id)).c_str() : "-");
        lv_label_set_text(status, board.c_str());
        lv_label_set_text(message, notice.c_str());
    }
};

std::string display_path()
{
    if (const char *value = std::getenv("LV_LINUX_FBDEV_DEVICE")) return value;
    if (access("/dev/fb_lcd", R_OK | W_OK) == 0) return "/dev/fb_lcd";
    std::ifstream fb("/proc/fb");
    std::string line;
    while (std::getline(fb, line)) {
        if (line.find("fb_st7789v") != std::string::npos ||
            line.find("panel-mipi-dbid") != std::string::npos) {
            return "/dev/fb" + line.substr(0, line.find(' '));
        }
    }
    throw std::runtime_error("CPZ-Display fehlt");
}

std::string keyboard_path()
{
    if (const char *value = std::getenv("APP_KEY_INPUT_DEVICE")) return value;
    if (access(keyboard, R_OK) == 0) return keyboard;
    std::string match;
    for (const auto &event : std::filesystem::directory_iterator("/sys/class/input")) {
        const auto name = event.path().filename().string();
        if (name.rfind("event", 0) != 0) continue;
        std::ifstream file(event.path() / "device/name");
        std::string driver;
        if (std::getline(file, driver) && driver.find("tca8418") != std::string::npos) {
            if (!match.empty()) throw std::runtime_error("Mehrere CPZ-Tastaturen gefunden");
            match = "/dev/input/" + name;
        }
    }
    return match.empty() ? keyboard : match;
}
}

int main(int argc, char **argv)
{
    try {
        const bool self_test = argc == 2 && std::strcmp(argv[1], "--self-test") == 0;
        const bool smoke = argc == 2 && std::strcmp(argv[1], "--device-smoke") == 0;
        std::signal(SIGINT, [](int) { running = 0; });
        std::signal(SIGTERM, [](int) { running = 0; });
        lv_init();
        lv_tick_set_cb(tick);
        int fd = -1;
        if (self_test) {
            auto *display = lv_display_create(320, 170);
            static uint8_t buffer[320 * 20 * 2];
            lv_display_set_buffers(display, buffer, nullptr, sizeof(buffer),
                                   LV_DISPLAY_RENDER_MODE_PARTIAL);
            lv_display_set_flush_cb(display, [](lv_display_t *d, const lv_area_t *, uint8_t *) {
                lv_display_flush_ready(d);
            });
        } else {
            const std::string path = display_path();
            const std::string input = keyboard_path();
            fd = open(input.c_str(), O_RDONLY | O_NONBLOCK | O_CLOEXEC);
            if (fd < 0) throw std::runtime_error("CPZ-Tastatur fehlt");
            auto *display = lv_linux_fbdev_create();
            if (!display) throw std::runtime_error("CPZ-Display konnte nicht geoeffnet werden");
            lv_linux_fbdev_set_file(display, path.c_str());
        }
        {
            Panel panel;
            if (self_test) {
                panel.self_test();
                running = 0;
            } else {
                panel.start(Action::Status);
            }
            const auto deadline = tick() + 2500;
            while (running && (!smoke || static_cast<int32_t>(deadline - tick()) > 0)) {
                input_event event;
                while (read(fd, &event, sizeof(event)) == sizeof(event)) {
                    if (event.type == EV_KEY && event.value == 1) panel.press(event.code);
                }
                panel.poll();
                lv_timer_handler();
                std::this_thread::sleep_for(std::chrono::milliseconds(10));
            }
        }
        if (fd >= 0) close(fd);
        lv_deinit();
        return 0;
    } catch (const std::exception &error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
