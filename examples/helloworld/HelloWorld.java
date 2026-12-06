/*
 * Source-level reconstruction from the class behavior used in the
 * P905i preservation experiment. The original source file was not retained.
 * This sample is not a handset installer and contains no authorization data.
 */
import com.nttdocomo.ui.Display;
import com.nttdocomo.ui.IApplication;

public final class HelloWorld extends IApplication {
    public void start() {
        Display.setCurrent(new HelloCanvas());
    }
}
