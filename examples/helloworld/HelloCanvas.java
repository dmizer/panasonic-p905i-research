/* Source-level reconstruction from the preserved class behavior. */
import com.nttdocomo.ui.Canvas;
import com.nttdocomo.ui.Graphics;

public final class HelloCanvas extends Canvas {
    public void paint(Graphics graphics) {
        graphics.drawString("Hello, World!", 0, 12);
    }
}
